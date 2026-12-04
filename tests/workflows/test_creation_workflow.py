"""Research creation, start to finish over HTTP: proposal -> term paper -> collaboration -> clean-up."""
from app.models import CollaborationRequest, TermPaperCollaborator
from tests.helpers import first_id, login

LINK = "https://github.com/team/project"


def test_research_creation_workflow(client, db, make_user):
    make_user("ann@example.com")
    make_user("bob@example.com")
    cat = make_user("cat@example.com")

    # Ann proposes; Bob turns it into a term paper, which marks the proposal taken (B19).
    h = login(client, "ann@example.com")
    r = client.post("/proposals", data={"title": "Idea", "description": "**why**", "reference_links": "https://e.org/ref"}, headers=h)
    pid = first_id(r"/proposals/(\d+)\"", r.text)
    h = login(client, "bob@example.com")
    r = client.post(f"/proposals/{pid}/term-paper", data={"title": "TP", "github_repo_url": LINK}, headers=h)
    tid = int(r.headers["HX-Redirect"].rsplit("/", 1)[1])
    assert "taken" in client.get(f"/proposals/{pid}").text
    assert client.post(f"/proposals/{pid}/term-paper", data={"title": "TP2", "github_repo_url": LINK}, headers=h).status_code == 409

    # Cat asks to join, Bob accepts (B21, B22); Cat leaves and must ask again to rejoin.
    h = login(client, "cat@example.com")
    r = client.post(f"/term-papers/{tid}/requests", data={"message": "can I help?"}, headers=h)
    rid = first_id(r"/collaboration-requests/(\d+)\"", r.text)
    h = login(client, "bob@example.com")
    assert "Remove" in client.post(f"/collaboration-requests/{rid}", data={"decision": "accept"}, headers=h).text
    h = login(client, "cat@example.com")
    r = client.delete(f"/term-papers/{tid}/collaborators/{cat.user_id}", headers=h)
    assert "No collaborators yet" in r.text
    r = client.post(f"/term-papers/{tid}/requests", data={}, headers=h)
    rid = first_id(r"/collaboration-requests/(\d+)\"", r.text)
    h = login(client, "bob@example.com")
    assert "Remove" in client.post(f"/collaboration-requests/{rid}", data={"decision": "accept"}, headers=h).text
    assert db.query(TermPaperCollaborator).filter_by(collaborator_status="active").count() == 1  # the same row, reactivated

    # Bob deletes the term paper: members and requests go with it and the proposal is free again (B19).
    assert client.delete(f"/term-papers/{tid}", headers=h).status_code == 200
    assert db.query(TermPaperCollaborator).count() == 0 and db.query(CollaborationRequest).count() == 0
    assert "available" in client.get(f"/proposals/{pid}").text

    # Ann can now delete her proposal.
    h = login(client, "ann@example.com")
    assert client.delete(f"/proposals/{pid}", headers=h).status_code == 200
    assert client.get(f"/proposals/{pid}").status_code == 404
