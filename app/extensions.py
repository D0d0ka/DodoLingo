"""DodoStack SQLAlchemy sessions with bounded query pagination."""
from __future__ import annotations

from dataclasses import dataclass
import sqlite3

from sqlalchemy import event
from sqlalchemy.orm import Query
from dodo.orm import Database
from dodo.pagination import paginate
from dodo.web import abort


@dataclass
class Page:
    items: list
    paging: object

    @property
    def total(self): return self.paging.total
    @property
    def page(self): return self.paging.page
    @property
    def pages(self): return self.paging.pages
    @property
    def has_prev(self): return self.paging.has_previous
    @property
    def has_next(self): return self.paging.has_next
    @property
    def prev_num(self): return self.page - 1
    @property
    def next_num(self): return self.page + 1


class ServiceQuery(Query):
    def first_or_404(self):
        item = self.first()
        if item is None:
            abort(404)
        return item

    def paginate(self, *, page=1, per_page=24, error_out=False):
        paging = paginate(self.order_by(None).count(), page=page, per_page=per_page)
        return Page(self.limit(paging.per_page).offset(paging.offset).all(), paging)


class ServiceDatabase(Database):
    def __init__(self):
        super().__init__()
        self.session.configure(query_cls=ServiceQuery)

    def init_app(self, app):
        super().init_app(app)
        @event.listens_for(self.engine, 'connect')
        def foreign_keys(connection, _record):
            if isinstance(connection, sqlite3.Connection):
                connection.execute('PRAGMA foreign_keys=ON')

    def drop_all(self):
        self.Model.metadata.drop_all(self.engine)


db = ServiceDatabase()
