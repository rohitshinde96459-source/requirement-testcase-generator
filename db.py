from datetime import datetime
from sqlalchemy import create_engine, String, Text, ForeignKey, JSON, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

engine = create_engine("sqlite:///app.db", connect_args={"check_same_thread": False})
event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
Session = sessionmaker(engine)

class Base(DeclarativeBase):
    id: Mapped[int] = mapped_column(primary_key=True)

class Project(Base):
    __tablename__ = "projects"
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")

class Requirement(Base):
    __tablename__ = "requirements"
    __table_args__ = {"sqlite_autoincrement": True}
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(default="Functional")

class TestCase(Base):
    __tablename__ = "testcases"
    __table_args__ = {"sqlite_autoincrement": True}
    requirement_id: Mapped[int] = mapped_column(ForeignKey("requirements.id", ondelete="CASCADE"))
    scenario: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    preconditions: Mapped[str] = mapped_column(Text)
    steps: Mapped[str] = mapped_column(Text)
    test_data: Mapped[str] = mapped_column(Text)
    expected: Mapped[str] = mapped_column(Text)
    priority: Mapped[str]
    test_type: Mapped[str]
    status: Mapped[str] = mapped_column(default="Not Run")

class Activity(Base):
    __tablename__ = "activities"
    message: Mapped[str]
    at: Mapped[datetime] = mapped_column(default=datetime.now)

Base.metadata.create_all(engine)
