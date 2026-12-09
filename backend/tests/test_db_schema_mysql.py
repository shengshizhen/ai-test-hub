from sqlalchemy.schema import CreateIndex, CreateTable

from sqlalchemy.dialects import mysql

from app.db.models import Base


def test_mysql_metadata_compiles_for_all_tables():
    dialect = mysql.dialect()

    for table in Base.metadata.sorted_tables:
        sql = str(CreateTable(table).compile(dialect=dialect))
        assert f"CREATE TABLE {table.name}" in sql


def test_mysql_does_not_create_wrong_unique_default_index():
    dialect = mysql.dialect()
    model_configs = Base.metadata.tables["model_configs"]

    index_sql = [
        str(CreateIndex(index).compile(dialect=dialect))
        for index in model_configs.indexes
    ]

    assert not any(
        "CREATE UNIQUE INDEX ux_model_configs_default_per_project ON model_configs (project_id)" in sql
        for sql in index_sql
    )
