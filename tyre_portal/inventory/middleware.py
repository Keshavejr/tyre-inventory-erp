import os
import winsound
from django.conf import settings

class ErrorSoundMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.sound_path = os.path.join(settings.BASE_DIR, "faah.wav")

    def __call__(self, request):
        try:
            response = self.get_response(request)
            return response
        except Exception as e:
            try:
                winsound.PlaySound(self.sound_path, winsound.SND_FILENAME)
            except:
                pass
            raise e