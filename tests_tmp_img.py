from PIL import Image
img = Image.new("RGB", (50, 50), color=(100, 150, 200))
img.save(r"C:\UVIE\uvie\tmp_test.png")
print("created")
