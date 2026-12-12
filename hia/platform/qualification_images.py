"""Qualification-only loading of immutable native images with process lifetime.

The legacy helpers passed /proc/self/fd/N to dlopen and then closed N. Its
pathname cache can still name the earlier image when that descriptor is reused.
Use the actual process id as a separate pathname namespace, and keep every new
sealed descriptor and library alive. No runtime business decision lives here.
"""
import ctypes
import fcntl
import hashlib
import os
import threading


_IMAGE_LOCK = threading.Lock()
_IMAGES = {}


def load_image(raw, name="qualification-image"):
    if type(raw) is not bytes:
        raise TypeError("Native image must be immutable bytes")
    digest = hashlib.sha256(raw).hexdigest()
    with _IMAGE_LOCK:
        if digest in _IMAGES:
            return _IMAGES[digest][1]
        descriptor = os.memfd_create(name, os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC)
        try:
            position = 0
            while position < len(raw):
                count = os.write(descriptor, raw[position:])
                if count <= 0:
                    raise OSError("Native image write did not make progress")
                position += count
            fcntl.fcntl(descriptor, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
            library = ctypes.CDLL("/proc/" + str(os.getpid()) + "/fd/" + str(descriptor))
        except BaseException:
            os.close(descriptor)
            raise
        _IMAGES[digest] = (descriptor, library)
        return library
