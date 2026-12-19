---
name: integration-test
description: Write a Spring Boot integration test backed by a real database with Testcontainers.
---

# Integration test

1. Annotate the class with `@SpringBootTest` and `@Testcontainers`.
2. Start PostgreSQL with `@Container static PostgreSQLContainer<?> db = new PostgreSQLContainer<>("postgres:16")` and wire it with `@DynamicPropertySource`.
3. Arrange data through repositories, act through the service, assert on returned values and on the database state.
4. Do not mock the repository layer in an integration test.
