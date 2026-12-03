from rest_framework.exceptions import APIException


class GameConflict(APIException):
    status_code = 409
    default_detail = "Bu işlem şu an yapılamaz."
    default_code = "game_conflict"
