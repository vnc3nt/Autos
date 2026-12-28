from flask_restful import Resource


class Apicheck(Resource):
    def get(self):
        return {"status": "ok"}
