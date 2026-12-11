"""Alembic context provided by the service; no Flask globals or absolute imports."""
from alembic import context

config = context.config
connection = config.attributes.get('connection')
if connection is None:
    raise RuntimeError('Run migrations through the Dodolingo maintenance command.')
context.configure(connection=connection,
                  target_metadata=config.attributes['target_metadata'], render_as_batch=True)
with context.begin_transaction():
    context.run_migrations()
