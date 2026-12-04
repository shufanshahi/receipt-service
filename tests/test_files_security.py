import pytest


@pytest.mark.parametrize("name", ["../receipts.db", "/etc/passwd", "..", ".", "a\x00.docx", "x" * 400 + ".docx"])
def test_files_rejects_anything_outside_the_output_folder(client, name):
    assert client.get("/files", params={"name": name}).status_code == 404


def test_files_rejects_a_docx_outside_the_output_folder(client, output_dir):
    (output_dir.parent / "secret.docx").write_bytes(b"secret")
    assert client.get("/files", params={"name": "../secret.docx"}).status_code == 404


def test_files_serves_a_generated_receipt(client, output_dir):
    (output_dir / "YASS-R-5.docx").write_bytes(b"doc")
    response = client.get("/files", params={"name": "YASS-R-5.docx"})
    assert response.status_code == 200
    assert response.content == b"doc"
