try:
    import skimage
    print("skimage available", skimage.__version__)
except Exception as e:
    print("skimage unavailable", repr(e))
try:
    import numpy
    print("numpy available", numpy.__version__)
except Exception as e:
    print("numpy unavailable", repr(e))
