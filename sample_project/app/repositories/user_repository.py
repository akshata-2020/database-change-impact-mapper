def find_user(user_id):

    query = """
        SELECT id, name, email
        FROM users
        WHERE id = %s
    """

    return query


def find_user_by_email(email):

    query = """
        SELECT id, name, email
        FROM users
        WHERE email = %s
    """

    return query