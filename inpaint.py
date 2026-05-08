from simple_lama_inpainting import SimpleLama
from PIL import Image

simple_lama = SimpleLama(device="cuda")

img_path = "1.png"
mask_path = "1.png"

image = Image.open(img_path)
mask = Image.open(mask_path).convert('L')

result = simple_lama(image, mask)
result.save("inpainted.png")