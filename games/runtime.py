"""Platform hints that must be set before SDL initializes controller devices."""
import os,sys

def configure():
    if sys.platform=='darwin':
        # This trainer does not use rumble, adaptive triggers or motion sensors.
        # Keep Bluetooth PlayStation devices in basic input report mode.
        os.environ.setdefault('SDL_JOYSTICK_HIDAPI_PS4_RUMBLE','0')
        os.environ.setdefault('SDL_JOYSTICK_HIDAPI_PS5_RUMBLE','0')
        os.environ.setdefault('SDL_VIDEO_HIGHDPI_DISABLED','0')
