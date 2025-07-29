db.migration.create:
	@echo "Creating migration"
	@alembic -c ./chronix/alembic.ini revision --autogenerate -m "$(msg)"

db.migration.upgrade:
	@echo "Upgrading migration"
	@alembic  -c ./chronix/alembic.ini upgrade head

db.migration.downgrade:
	@echo "Downgrading migration"
	@alembic  -c ./chronix/alembic.ini downgrade -1
