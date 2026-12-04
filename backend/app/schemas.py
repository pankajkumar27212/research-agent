from pydantic import BaseModel, Field

class ResearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=500)

class ResearchCreated(BaseModel):
    run_id: str