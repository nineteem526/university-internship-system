"""Offline synthetic document authorization matrix; run directly with Python."""
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="document_access_") as tmp:
    root = Path(tmp)
    os.environ.update(DATABASE_URL=f"sqlite:///{root / 'test.db'}", UPLOAD_ROOT=str(root / 'uploads'), ENV_FILE=str(root / 'empty.env'))
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from fastapi import FastAPI, Header
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker
    from app.database import Base, engine, get_db
    from app.auth import get_current_user
    from app.models import User, InternshipTask, TaskParticipant, DocCategory, TaskDocument
    from app.routers import documents

    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    documents.UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    with Session() as db:
        users = [User(id=i, username=f'u{i}', name=f'U{i}', role=role, password_hash='unused') for i, role in [(1,'admin'),(2,'teacher'),(3,'teacher'),(4,'teacher'),(5,'student'),(6,'teacher')]]
        db.add_all(users)
        db.flush()
        def task(i, owner, previous=None):
            return InternshipTask(id=i, semester='synthetic', course_code=f'C{i}', course_name='Test', course_category='Test', internship_type='Test', class_name='Test', student_count=1, signup_deadline=datetime(2030,1,1), responsible_teacher_id=owner, previous_task_id=previous)
        db.add_all([task(1,2), task(3,4)])
        db.flush()
        db.add_all([task(2,2,1), task(4,4,1)])
        db.flush()
        db.add_all([TaskParticipant(task_id=1,teacher_id=3), TaskParticipant(task_id=2,teacher_id=3), TaskParticipant(task_id=2,teacher_id=6)])
        db.add_all([DocCategory(id=1,name='Global',task_id=None), DocCategory(id=2,name='Other',task_id=3)])
        db.flush()
        for i, t in [(1,1),(2,2),(3,3)]:
            (documents.UPLOAD_ROOT / f'{i}.txt').write_text(f'synthetic {i}')
            db.add(TaskDocument(id=i,task_id=t,category_id=1,uploader_id=2,file_name=f'{i}.txt',stored_path=f'uploads/{i}.txt',file_size=11,mime_type='text/plain'))
        db.commit()
    app=FastAPI(); app.include_router(documents.router)
    def get_session():
        with Session() as db: yield db
    def current_user(x_test_user: int = Header()):
        with Session() as db: return db.get(User,x_test_user)
    app.dependency_overrides[get_db]=get_session
    app.dependency_overrides[get_current_user]=current_user
    client=TestClient(app)
    def h(i): return {'X-Test-User':str(i)}
    def tree(i,t): return client.get('/api/doc-categories/tree', params={'task_id':t},headers=h(i))
    def clone(i,t,source,cat=None): return client.post(f'/api/tasks/{t}/documents/copy-from-previous',headers=h(i),json={'source_doc_id':source,'target_category_id':cat})
    def upload(i,t,cat=1): return client.post(f'/api/tasks/{t}/documents/upload',headers=h(i),data={'category_id':str(cat)},files={'file':('synthetic.txt',b'fixture','text/plain')})
    def dl(i,d): return client.get(f'/api/documents/{d}/download',headers=h(i))
    def delete(i,d): return client.delete(f'/api/documents/{d}',headers=h(i))
    for i in (1,2,3):
        assert tree(i,2).status_code==200
        assert dl(i,2).status_code==200
        assert upload(i,2).status_code==200
    with Session() as db:
        before = db.query(TaskDocument).count()
    original_file = (documents.UPLOAD_ROOT / '2.txt').read_bytes()
    for i in (4,5):
        denied, missing = tree(i,2), tree(i,9999)
        assert denied.status_code == missing.status_code == 404 and denied.json() == missing.json()
        denied, missing = dl(i,2), dl(i,9999)
        assert denied.status_code == missing.status_code == 404 and denied.json() == missing.json()
    assert upload(4,2).status_code==404
    assert upload(5,2).status_code==403
    denied, missing = delete(4,2), delete(4,9999)
    assert denied.status_code == missing.status_code == 404 and denied.json() == missing.json()
    with Session() as db:
        assert db.query(TaskDocument).count() == before
    assert (documents.UPLOAD_ROOT / '2.txt').read_bytes() == original_file
    hidden=tree(6,2).json()
    assert not hidden['has_previous_task'] and hidden['previous_task_id'] is None and not hidden['all_previous_documents']
    assert clone(6,2,1).status_code==clone(6,2,9999).status_code==404
    assert clone(2,4,1).status_code==404  # source access alone does not grant destination
    assert clone(2,2,3).status_code==404  # another task is not the linked predecessor
    assert clone(2,2,1,2).status_code==404  # category belongs to another task
    assert upload(2,2,2).status_code==404
    for i in (1,2,3):
        response=clone(i,2,1)
        assert response.status_code==200, response.text
        assert dl(i,response.json()['id']).content==b'synthetic 1'
        assert delete(i,response.json()['id']).status_code==200
    assert dl(2,2).status_code==200
    print('DOCUMENT AUTHORIZATION MATRIX PASSED')
