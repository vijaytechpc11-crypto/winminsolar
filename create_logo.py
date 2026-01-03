from PIL import Image, ImageDraw, ImageFont

def create_logo():
    # Create white canvas
    img = Image.new('RGB', (300, 100), color='white')
    d = ImageDraw.Draw(img)
    
    # Draw "WINMIN" in Purple
    # Since we might not have fonts, we'll draw simple text or just rectangles
    # But PIL default font is tiny.
    # Let's just draw a colored circle/logo graphic and text
    
    # Orange Sun/logo part
    d.ellipse([10, 10, 90, 90], fill='#FF6D00')
    
    # Text fallback (since we might not have a ttf loaded)
    # loading default font
    # We will just write "WINMIN SOLAR" manually or rely on the graphic being the 'logo' and text being in the HTML/PDF header.
    # But the PDF requirement says "Logo top left".
    
    # Let's try to load a basic font, if fails, just use rectangles
    try:
        # Drawing a simple 'W'
        points = [(110, 20), (130, 80), (150, 40), (170, 80), (190, 20)]
        d.line(points, fill='#8E24AA', width=5)
    except:
        pass

    img.save('static/logo.png')
    print("Logo created")

if __name__ == "__main__":
    create_logo()
