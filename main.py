from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes.insights import router as insights_router

app = FastAPI(title="Investrio Insights API", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://127.0.0.1:8080"],  # Allow your frontend
    allow_credentials=True,
    allow_methods=["*"],  # Allow all HTTP methods
    allow_headers=["*"],  # Allow all headers
)

# Incluir las rutas de insights
app.include_router(insights_router, prefix="/api/v1", tags=["insights"])

@app.get("/")
async def root():
    return {"message": "Investrio Insights API is running"}
