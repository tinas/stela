# Service layer

- Controllers translate HTTP to method calls and back. Business rules live in `@Service` classes.
- Inject dependencies through the constructor. Do not use field injection.
- Put `@Transactional` on public service methods only. Spring applies it through a proxy, so it has no effect on private methods or on calls from inside the same class.
- Return domain objects from services. Map them to response DTOs in the controller.
