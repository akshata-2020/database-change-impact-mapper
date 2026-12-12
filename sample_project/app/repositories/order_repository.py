def find_orders(user_id):

    query = """
        SELECT id, user_id, amount
        FROM orders
        WHERE user_id = %s
    """

    return query