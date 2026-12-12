
from app.repositories.user_repository import find_user


def get_user_details(user_id):

    user = find_user(user_id)

    return user
