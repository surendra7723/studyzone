DJANGO = uv run --env-file .env python manage.py

.PHONY: run migrate makemigrations shell dbshell test createsuperuser django

run:
	$(DJANGO) runserver $(ARGS)

migrate:
	$(DJANGO) migrate $(ARGS)

makemigrations:
	$(DJANGO) makemigrations $(ARGS)

shell:
	$(DJANGO) shell $(ARGS)

dbshell:
	$(DJANGO) dbshell $(ARGS)

test:
	$(DJANGO) test $(ARGS)

createsuperuser:
	$(DJANGO) createsuperuser $(ARGS)

django:
	$(DJANGO) $(CMD) $(ARGS)
