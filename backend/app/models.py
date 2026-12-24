"""SQLAlchemy ORM mappings reflected from the versioned PostgreSQL schema.

Call load_models once after migrations, then use models.users, models.dishes,
and other table names with sqlalchemy.orm.Session. Reflection keeps database
constraints and ORM metadata aligned with the migration source of truth.
"""
from sqlalchemy.ext.automap import automap_base


def load_models(engine):
    base = automap_base()
    base.prepare(autoload_with=engine, generate_relationship=lambda *args, **kwargs: None)
    return base.classes
