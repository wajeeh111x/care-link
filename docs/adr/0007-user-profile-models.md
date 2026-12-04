# 0007: User/profile persistence foundations

Date: 2026-12-04
Status: Accepted for requested Phase 2.1

Continue existing Neon PostgreSQL 18 (user-confirmed deviation from brief PG16),
SQLAlchemy 2 and Alembic. Only users, patient_profiles and doctor_profiles are added.
UUID user keys, normalized lowercase/trimmed unique emails, explicit role (no admin
default), active default true, timezone-aware database creation timestamp.
Roles and verification states use Python string enums plus named PostgreSQL CHECK
constraints rather than native enums, making later alterations simpler.

Profiles are optional one-to-one records keyed by user ID. Composite foreign keys
(id, role) plus fixed profile-role checks prevent a patient acquiring a doctor
profile or an admin acquiring either profile through direct SQL. Cascade deletes
remove profiles only; future clinical retention policy must be reviewed before
account-deletion endpoints. Identity roles cannot be changed beneath a profile.
Doctors default pending. Fee uses fixed decimal, nonnegative checks; ratings and
consultation types are constrained. Status/city has a discovery index. License
numbers are required but not globally unique: jurisdiction rules remain unresolved.

Patient fields follow brief: full_name, dob, gender, phone, city, blood_group and
emergency_contact. Optional demographic fields allow incomplete profiles. Gender
is free text, not a clinically assumed enum; blood group nullable means unknown.
Doctor fields include full name, gender, photo URL, qualifications, license,
experience, fee, consultation types, city, clinic, bio and rating aggregates.
Specialties/many-to-many and normalized doctor_languages, search_vector and availability
are explicitly deferred to discovery/profile capabilities; no unrelated tables now.

Password hashes are required and never included in repr. Deferred loading with
raiseload requires explicit selection by future authentication code. This is not
an API serialization guarantee: future schemas must explicitly exclude hashes.
Hashing algorithm and email syntax validation belong to the next auth milestone;
no public admin registration or credentials endpoints are introduced here.

Alembic revision is a frozen schema snapshot, not imports of mutable model metadata.
Tests inject a connection into env.py, use a unique temporary schema within
carelink_test and roll back all DDL/data. No test downgrades touch development or
existing public test data. Apply development upgrade only after test roundtrip,
constraints and metadata parity pass. No production migration or push authorized.
