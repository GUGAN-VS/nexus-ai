"""Feature modules (ARCHITECTURE §1.3).

Each module owns its tables and will usually have:
- router.py: HTTP only, mapping URLs to functions
- service.py: the rules and logic, also called by the worker and by other modules
- models.py: database tables
- schemas.py: the shape of request and response data

Modules call each other's service functions, never each other's URLs.
"""
