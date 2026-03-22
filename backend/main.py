from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Header
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware


import json
import os
import uuid
from PIL import Image
import io

# Constants for Security
ADMIN_PASSWORD = "Admin123"  # Change this to your real password
ADMIN_TOKEN = "datingpartner_secure_session_v1"   # This is the "key" the browser will hold
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000")


app = FastAPI()



# Enable CORS so the browser doesn't block requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create folders if they don't exist
os.makedirs("uploads", exist_ok=True)


# Mount the uploads folder so images are accessible via URL
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

DB_FILE = "products.json"
DB_PRODUCTS = "products.json"
DB_INQUIRIES = "inquiries.json"







@app.get("/get-products")
async def get_products():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r") as f:
            return json.load(f)
    return []

@app.post("/admin-login")
async def admin_login(password: str = Form(...)):
    if password == ADMIN_PASSWORD:
        return {"token": ADMIN_TOKEN}
    raise HTTPException(status_code=401, detail="Invalid Password")

@app.post("/add-product")
async def add_product(
    title: str = Form(...),
    
    description: str = Form(...),
    phone: str = Form(...),
    whatsapp: str = Form(...),
    images: list[UploadFile] = File(...),
    video: UploadFile = File(None),
    x_admin_token: str = Header(None)
):
    # Notice 'price' is GONE from the arguments above.
    # If it's not here, FastAPI won't look for it in the form.
    if x_admin_token != ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="Unauthorized")
    # ... (Keep the rest of the saving logic the same)
    product_id = str(uuid.uuid4())
    media_urls = []
    
    # Save Images
    for img in images[:3]:
        file_ext = img.filename.split(".")[-1]
        filename = f"{uuid.uuid4()}.jpg"
        path = f"uploads/{filename}"
        content = await img.read()
        with Image.open(io.BytesIO(content)) as pillow_img:
            if pillow_img.mode in ("RGBA", "P"):
                pillow_img = pillow_img.convert("RGB")
                if pillow_img.width > 1200:
                    output_size = (1200, int((1200/pillow_img.width) * pillow_img.height))
                    pillow_img = pillow_img.resize(output_size, Image.LANCZOS)
            
            pillow_img.save(path, "JPEG", quality=80, optimize=True)
        media_urls.append(f"{BASE_URL}/{path}")

    # Save Video
    if video and video.filename:
        v_ext = video.filename.split(".")[-1]
        v_name = f"vid_{uuid.uuid4()}.{v_ext}"
        v_path = f"uploads/{v_name}"
        with open(v_path, "wb") as f:
            f.write(await video.read())
        media_urls.append(f"{BASE_URL}/{v_path}")

    new_product = {
        "id": product_id,
        "title": title,
        "desc": description,
        "phone": phone,
        "whatsapp": whatsapp,
        "media": media_urls
    }

    products = []
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r") as f:
            products = json.load(f)
    
    products.append(new_product)
    with open(DB_FILE, "w") as f:
        json.dump(products, f)

    return {"message": "Success", "id": product_id}

# --- DELETE PRODUCT ---
@app.delete("/delete-product/{p_id}")
async def delete_product(p_id: str, x_admin_token: str = Header(None)):
    if x_admin_token != ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="Unauthorized")
    products = []
    if os.path.exists(DB_PRODUCTS):
        with open(DB_PRODUCTS, "r") as f:
            products = json.load(f)
    
    # 1. Find the product first to get its file paths
    product_to_delete = next((p for p in products if p.get('id') == p_id), None)
    
    if product_to_delete:
        # 2. Delete the actual files from the /uploads folder
        for media_url in product_to_delete.get('media', []):
            # FIX: We use split to handle any domain/IP changes automatically
            # This takes everything after "8000/" to get the "uploads/file.jpg" path
            try:
                relative_path = media_url.split("/uploads/")[-1]
                relative_path = f"uploads/{relative_path}"
                
                if os.path.exists(relative_path):
                    os.remove(relative_path)
                    print(f"Successfully removed: {relative_path}")
                else:
                    # Debugging: this helps you see what path Python is actually looking for
                    print(f"Path not found: {relative_path}")
            except Exception as e:
                print(f"Error deleting file: {e}")

    # 3. Filter the JSON list
    new_products = [p for p in products if p.get('id') != p_id]
    
    with open(DB_PRODUCTS, "w") as f:
        json.dump(new_products, f)
        
    return {"status": "Product and physical files deleted"}
# --- SUBMIT INQUIRY (From Frontend) ---
@app.post("/submit-inquiry")
async def submit_inquiry(
    name: str = Form(...), 
    email: str = Form(...), 
    phone: str = Form(...),    # Add this line
    address: str = Form(...),  # Add this line
    message: str = Form(...)
):
    inquiries = []
    if os.path.exists(DB_INQUIRIES):
        with open(DB_INQUIRIES, "r") as f:
            inquiries = json.load(f)
    
    inquiries.append({
        "id": str(uuid.uuid4()),
        "name": name,
        "email": email,
        "phone": phone,        # Add this line
        "address": address,    # Add this line
        "message": message
    })

    with open(DB_INQUIRIES, "w") as f:
        json.dump(inquiries, f, indent=4)
    
    return {"status": "success"}

# --- GET INQUIRIES (For Admin Panel) ---
@app.get("/get-inquiries")
async def get_inquiries():
    if os.path.exists(DB_INQUIRIES):
        with open(DB_INQUIRIES, "r") as f:
            return json.load(f)
    return []


import uvicorn

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)