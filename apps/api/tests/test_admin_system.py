def test_admin_routes_are_registered():
    from app.routers.admin_system import router
    paths = {route.path for route in router.routes}
    assert "/admin/dashboard" in paths and "/admin/users" in paths and "/admin/audit" in paths
