import random
import os

def random4ik():
    image_folder = 'images'
    image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.bmp']
    
    if not os.path.exists(image_folder):
        return 'no_images'
    
    all_files = os.listdir(image_folder)
    image_files = [f for f in all_files 
                  if any(f.lower().endswith(ext) for ext in image_extensions)]
    
    if not image_files:
        return 'no_images'
    
    random_image = random.choice(image_files)
    return os.path.join(image_folder, random_image)