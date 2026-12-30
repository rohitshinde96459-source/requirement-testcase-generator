import csv, io, os
from typing import Literal
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, UploadFile, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
import ai
from db import Session, Project, Requirement, TestCase, Activity

load_dotenv()
app = FastAPI(title="Requirement-to-Testcase Generator")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","), allow_methods=["*"], allow_headers=["*"])
Priority = Literal["Critical", "High", "Medium", "Low"]

class Strict(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
class ProjectIn(Strict):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
class RequirementIn(Strict):
    project_id: int
    text: str = Field(min_length=3, max_length=4000)
    category: Literal["Functional", "Non-functional"] = "Functional"
class GenerateIn(Strict):
    project_id: int
    text: str = ""
    test_type: str = "All"
    priority: Priority = "High"
class CasePatch(Strict):
    title: str | None = Field(None, min_length=1)
    steps: str | None = None
    test_data: str | None = None
    expected: str | None = None
    priority: Priority | None = None
    status: Literal["Not Run", "Passed", "Failed", "Blocked"] | None = None

def row(o):
    d = {c.name: getattr(o, c.name) for c in o.__table__.columns}
    if isinstance(o, Requirement): d["code"] = f"REQ-{o.id:03}"
    if isinstance(o, TestCase): d.update(code=f"TC-{o.id:04}", req_code=f"REQ-{o.requirement_id:03}")
    return d

def get(s, model, id):
    o = s.get(model, id)
    if not o: raise HTTPException(404, f"{model.__name__} not found")
    return o

def save(model, data, id=None):
    with Session.begin() as s:
        if "project_id" in data: get(s, Project, data["project_id"])
        o = get(s, model, id) if id else model()
        for k, v in data.items(): setattr(o, k, v)
        s.add(o); s.flush()
        s.add(Activity(message=f"{'Updated' if id else 'Created'} {model.__name__} #{o.id}"))
        return row(o)

def remove(model, id):
    with Session.begin() as s:
        s.delete(get(s, model, id))
        s.add(Activity(message=f"Deleted {model.__name__} #{id}"))
    return {"deleted": id}

def data(project_id=None):
    with Session() as s:
        projects = [row(x) for x in s.scalars(select(Project))]
        q = select(Requirement)
        if project_id: q = q.where(Requirement.project_id == project_id)
        reqs = [row(x) for x in s.scalars(q)]
        ids = {r["id"] for r in reqs}
        cases = [row(x) for x in s.scalars(select(TestCase)) if x.requirement_id in ids]
    return projects, reqs, cases

def analyse(project_id=None):
    projects, reqs, cases = data(project_id)
    gaps, trace, want, have = [], [], 0, 0
    severity = {"Positive": "Critical", "Security": "Critical", "Negative": "High", "Boundary": "Medium", "Validation": "Medium", "Functional": "High", "Error Handling": "Low"}
    for r in reqs:
        mine = [c for c in cases if c["requirement_id"] == r["id"]]
        need = ai.expected_types(r["text"])
        missing = [t for t in need if t not in {c["test_type"] for c in mine}]
        want += len(need); have += len(need) - len(missing)
        gaps += [dict(req_code=r["code"], issue=f"Missing {t.lower()} test case", severity=severity[t], recommendation=f"Generate a {t.lower()} test for this requirement.", kind="missing") for t in missing]
        gaps += [dict(req_code=r["code"], issue=i, severity=sv, recommendation=rec, kind="quality") for i, sv, rec in ai.issues(r["text"])]
        status = "Uncovered" if not mine else "Partial" if missing else "Covered"
        trace.append({**r, "status": status, "cases": mine})
    return projects, reqs, cases, gaps, trace, round(100 * have / want) if want else 0

@app.get("/api/projects")
def projects(): return data()[0]
@app.post("/api/projects", status_code=201)
def add_project(p: ProjectIn): return save(Project, p.model_dump())
@app.put("/api/projects/{id}")
def edit_project(id: int, p: ProjectIn): return save(Project, p.model_dump(), id)
@app.delete("/api/projects/{id}")
def del_project(id: int): return remove(Project, id)

@app.get("/api/requirements")
def requirements(project_id: int | None = None): return data(project_id)[1]
@app.post("/api/requirements", status_code=201)
def add_req(r: RequirementIn): return save(Requirement, r.model_dump())
@app.put("/api/requirements/{id}")
def edit_req(id: int, r: RequirementIn): return save(Requirement, r.model_dump(), id)
@app.delete("/api/requirements/{id}")
def del_req(id: int): return remove(Requirement, id)

@app.post("/api/projects/{id}/upload")
def upload(id: int, file: UploadFile):
    raw, name = file.file.read(5_000_001), (file.filename or "").lower()
    if len(raw) > 5_000_000: raise HTTPException(413, "File must be under 5 MB")
    try:
        if name.endswith(".txt"): text = raw.decode("utf-8-sig")
        elif name.endswith(".pdf"):
            from pypdf import PdfReader
            text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(raw)).pages)
        elif name.endswith(".docx"):
            from docx import Document
            text = "\n".join(p.text for p in Document(io.BytesIO(raw)).paragraphs)
        else: raise HTTPException(415, "Upload a TXT, PDF or DOCX file")
    except HTTPException: raise
    except Exception: raise HTTPException(422, "Could not read that file")
    lines = [l.strip(" -•\t")[:4000] for l in text.splitlines()]
    return [save(Requirement, {"project_id": id, "text": l, "category": "Functional"}) for l in lines if len(l) >= 10]

@app.post("/api/generate")
def generate(g: GenerateIn):
    if g.test_type != "All" and g.test_type not in ai.TYPES: raise HTTPException(422, "Unknown test type")
    for line in g.text.splitlines():
        if len(line.strip()) >= 3: save(Requirement, RequirementIn(project_id=g.project_id, text=line).model_dump())
        # pasted lines become requirements, then every requirement in the project is processed
    _, reqs, cases = data(g.project_id)
    created, engines = [], set()
    for r in reqs:
        done = {c["test_type"] for c in cases if c["requirement_id"] == r["id"]}
        kinds = [k for k in (ai.expected_types(r["text"]) if g.test_type == "All" else [g.test_type]) if k not in done]
        if not kinds: continue
        new, engine = ai.generate(r["text"], kinds); engines.add(engine)
        created += [save(TestCase, {**c, "requirement_id": r["id"], "priority": g.priority}) for c in new]
    return {"created": len(created), "engines": sorted(engines), "cases": created}

@app.get("/api/testcases")
def testcases(project_id: int | None = None): return data(project_id)[2]
@app.patch("/api/testcases/{id}")
def edit_case(id: int, p: CasePatch): return save(TestCase, p.model_dump(exclude_none=True), id)
@app.delete("/api/testcases/{id}")
def del_case(id: int): return remove(TestCase, id)
@app.get("/api/gaps")
def gaps(project_id: int | None = None): return analyse(project_id)[3]
@app.get("/api/traceability")
def traceability(project_id: int | None = None): return analyse(project_id)[4]

@app.get("/api/dashboard")
def dashboard(project_id: int | None = None):
    projects, reqs, cases, gaps, trace, cov = analyse(project_id)
    count = lambda items, key: [{"name": n, "value": sum(i[key] == n for i in items)} for n in sorted({i[key] for i in items})]
    with Session() as s:
        acts = [row(a) for a in s.scalars(select(Activity).order_by(Activity.id.desc()).limit(8))]
    missing = sum(g["kind"] == "missing" for g in gaps)
    return dict(projects=len(projects), requirements=len(reqs), cases=len(cases), coverage=cov, missing=missing,
        critical=sum(c["priority"] == "Critical" for c in cases), by_type=count(cases, "test_type"), by_priority=count(cases, "priority"),
        by_status=count(trace, "status"), recent=projects[-5:][::-1], activities=acts,
        summary=f"{cov}% of expected test types are covered. {missing} test cases are missing and {len(gaps)-missing} requirement wording issues need review.",
        engine="LLM" if all(os.getenv(k) for k in ("LLM_API_URL", "LLM_API_KEY", "LLM_MODEL")) else "Rule-based")

@app.get("/api/export/{fmt}")
def export(fmt: Literal["csv", "xlsx", "pdf"], project_id: int | None = None):
    stats, cases = dashboard(project_id), data(project_id)[2]
    keys = ["code", "req_code", "scenario", "title", "preconditions", "steps", "test_data", "expected", "priority", "test_type", "status"]
    safe = lambda v: "'" + v if str(v).startswith(("=", "+", "-", "@")) else v  # spreadsheet formula injection
    table = [keys] + [[safe(c[k]) for k in keys] for c in cases]
    summary = [[k, stats[k]] for k in ("requirements", "cases", "coverage", "missing")]
    summary += [[f"{g}: {x['name']}", x["value"]] for g in ("by_priority", "by_type") for x in stats[g]]
    out = io.BytesIO()
    if fmt == "csv":
        t = io.StringIO(); csv.writer(t).writerows(table); out.write(t.getvalue().encode("utf-8-sig"))
    elif fmt == "xlsx":
        from openpyxl import Workbook
        wb = Workbook(); ws = wb.active; ws.title = "Test cases"
        for r in table: ws.append(r)
        ws2 = wb.create_sheet("Summary")
        for r in summary: ws2.append(r)
        wb.save(out)
    else:
        from xml.sax.saxutils import escape
        from reportlab.platypus import SimpleDocTemplate, Paragraph
        from reportlab.lib.styles import getSampleStyleSheet
        st = getSampleStyleSheet()
        story = [Paragraph("Test report", st["Title"])] + [Paragraph(f"{k}: {v}", st["Normal"]) for k, v in summary]
        for c in cases:
            story.append(Paragraph(escape(f"{c['code']} ({c['req_code']}) {c['title']}"), st["Heading3"]))
            story += [Paragraph(f"<b>{k}</b>: " + escape(str(c[k])).replace("\n", "<br/>"), st["Normal"]) for k in keys[4:]]
        SimpleDocTemplate(out).build(story)
    return Response(out.getvalue(), media_type="application/octet-stream", headers={"Content-Disposition": f"attachment; filename=testcases.{fmt}"})

if not data()[0]:  # demo data on an empty database
    pid = save(Project, {"name": "Demo: Online banking", "description": "Sample data"})["id"]
    for t in ["The user shall log in with email and a password of at least 8 characters.",
              "The system must allow a transfer of at most 50000 per day.", "Reports should load fast."]:
        save(Requirement, {"project_id": pid, "text": t, "category": "Functional"})
    generate(GenerateIn(project_id=pid, test_type="Positive", priority="Critical"))
