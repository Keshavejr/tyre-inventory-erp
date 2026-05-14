#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
import winsound

# ✅ SET SOUND FIRST (before anything runs)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sound_path = os.path.join(BASE_DIR, "faah.wav")

def play_error_sound(exc_type, exc_value, traceback):
    try:
        winsound.PlaySound(sound_path, winsound.SND_FILENAME)
    except:
        pass
    print("Error:", exc_value)

sys.excepthook = play_error_sound


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tyre_portal.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()