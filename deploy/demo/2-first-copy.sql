-- The copy visitors use; every night it is replaced by a new one (backend/app/demo/reset.py)
\connect postgres
CREATE DATABASE hr_demo TEMPLATE hr_demo_clean;
