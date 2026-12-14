.PHONY: up down test seed load-test

up:
	docker-compose up --build -d

down:
	docker-compose down

test:
	cd backend && pytest tests -v
	cd frontend && npm run lint && npm run build

seed:
	cd backend && alembic upgrade head && python seed_data.py && python scripts/load_knowledge.py && python scripts/embed_doctors.py

load-test:
	locust -f locustfile.py --headless -u 500 -r 50 -t 30s --host=http://localhost:8000
