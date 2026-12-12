
from app.services.user_service import get_user_details


def get(path):
    def decorator(function):
        return function
    return decorator


@get("/users/{user_id}")
def get_user(user_id):

    user = get_user_details(user_id)

    return {
        "user": user
    }
def post(path):
    def decorator(function):
        return function
    return decorator


@post("/users")
def create_user():

    user = get_user_details(1)

    return {
        "created_user": user
    }