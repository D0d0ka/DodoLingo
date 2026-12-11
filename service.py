"""DodoStack service entrypoint; the loader supplies the package and shared identity."""
from .app import create_app

app = create_app()
