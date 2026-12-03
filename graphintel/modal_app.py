import modal

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install_from_requirements("backend/requirements.txt")
    .add_local_dir("backend/app", remote_path="/root/app")
)
modal_app = modal.App("hybridgraphrag")

@modal_app.function(
    image=image,
    secrets=[modal.Secret.from_name("graphintel-secrets")],
    scaledown_window=300,
)
@modal.asgi_app()
def api():
    from app.main import app as fastapi_app
    return fastapi_app
