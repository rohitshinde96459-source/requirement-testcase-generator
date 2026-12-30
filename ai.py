import json, os, re, httpx

TYPES = ["Positive", "Negative", "Boundary", "Validation", "Functional", "Security", "Error Handling"]
VAGUE = r"\b(fast|quick(ly)?|easy|easily|user[- ]friendly|appropriate(ly)?|etc|some|several|secure(ly)?|efficient(ly)?|good|proper(ly)?|as needed|should be able|may|might)\b"
FIELDS = ["scenario", "title", "preconditions", "steps", "test_data", "expected"]

def expected_types(text):
    t = text.lower()
    out = ["Positive", "Negative", "Functional", "Error Handling"]
    if re.search(r"\d|limit|maximum|minimum|length|range", t): out.append("Boundary")
    if re.search(r"enter|input|field|email|password|form|upload|valid", t): out.append("Validation")
    if re.search(r"log ?in|password|auth|admin|payment|role|access|account|token", t): out.append("Security")
    return out

def issues(text):
    found = []
    vague = sorted({m.group(0) for m in re.finditer(VAGUE, text, re.I)})
    if vague: found.append(("Ambiguous requirement", "High", f"Replace vague terms ({', '.join(vague)}) with measurable criteria."))
    if len(text.split()) < 7 or not re.search(r"\b(shall|must|should|can|will|allows?)\b", text, re.I):
        found.append(("Incomplete requirement", "High", "State the actor, action, condition and expected outcome."))
    return found

def rule_case(req, kind):
    short = req.rstrip(". ")[:90]
    nums = re.findall(r"\d+", req)
    data, action, result = {
        "Positive": ("Valid data meeting all stated rules", "Perform the action with valid data", "The action succeeds as the requirement describes"),
        "Negative": ("Invalid or unauthorised data", "Perform the action with invalid data", "The action is rejected and no data changes"),
        "Boundary": (", ".join(f"{int(n)-1}, {n}, {int(n)+1}" for n in nums) or "Minimum, maximum and one beyond each", "Repeat the action with each boundary value", "Values within limits are accepted; others are rejected"),
        "Validation": ("Empty, whitespace, wrong format, special characters", "Submit each invalid input", "A clear field-level validation message appears"),
        "Functional": ("Typical business data", "Complete the whole workflow", "Output and stored data match the requirement"),
        "Security": ("' OR 1=1 --, <script>alert(1)</script>, expired session", "Attempt injection and unauthorised access", "Access is denied, input is neutralised and the attempt is logged"),
        "Error Handling": ("Network or server failure", "Trigger a failure during the action", "A helpful error appears and data stays consistent"),
    }[kind]
    return dict(test_type=kind, scenario=f"{kind}: {short}", title=f"Verify {kind.lower()} behaviour: {short[:60]}",
                preconditions="Application is running and the user has the required access",
                steps=f"1. Open the relevant feature\n2. {action}\n3. Observe the response", test_data=data, expected=result)

def generate(req, kinds):
    """Returns (cases, engine). Falls back to rules on missing config or any LLM error."""
    url, key, model = (os.getenv(k) for k in ("LLM_API_URL", "LLM_API_KEY", "LLM_MODEL"))
    if url and key and model:
        try:
            prompt = f"Requirement: {req}\nReturn only a JSON array with one test case per type in {kinds}. String keys: test_type, {', '.join(FIELDS)}."
            r = httpx.post(url, headers={"Authorization": f"Bearer {key}"}, timeout=60,
                           json={"model": model, "messages": [{"role": "user", "content": prompt}]})
            r.raise_for_status()
            raw = r.json()["choices"][0]["message"]["content"]
            items = json.loads(raw[raw.index("["):raw.rindex("]") + 1])
            cases = [{k: str(i[k]) for k in FIELDS + ["test_type"]} for i in items if i.get("test_type") in kinds]
            if cases: return cases, "llm"
        except Exception as e:
            print("LLM failed, using rules:", type(e).__name__)
    return [rule_case(req, k) for k in kinds], "rules"
