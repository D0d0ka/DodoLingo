"""Offline initialization only. DodoStack runs service:app on its shared listener."""
from __future__ import annotations

import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['init-db'], help='Create schema and add course content')
    parser.parse_args()
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / '.env')
    try:
        from app import create_app
    except ModuleNotFoundError as error:
        if error.name == 'dodo':
            parser.error('DodoStack must be on PYTHONPATH. This service does not run a separate web server.')
        raise
    app = create_app()
    with app.app_context():
        from app.database import initialize
        initialize()
    print('Dodolingo schema and course content are ready.')


if __name__ == '__main__':
    main()
