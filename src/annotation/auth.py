"""Rotate the shared login without replacing users, tasks, or annotations."""


def rotate_shared_password(user,password):
    if user is not None and user.email=='shared@clothing.local' and password:
        user.set_password(password)
        user.save(update_fields=['password'])
    return user
