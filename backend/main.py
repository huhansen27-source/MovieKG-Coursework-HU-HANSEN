"""FastAPI routes for fixed questions, film-specific solving, and graph exploration."""


from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from neo4j_conn import (
    ALL_QUESTIONS,
    CORPUS_QUESTIONS,
    FORMAL_QUESTIONS,
    MovieGraph,
    resolve_neo4j_settings,
)


kg_app: MovieGraph | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Open the Neo4j driver at startup and close it at shutdown."""
    global kg_app
    uri, user, password, database = resolve_neo4j_settings()
    kg_app = MovieGraph(uri, user, password, database)
    try:
        yield
    finally:
        kg_app.close()


app = FastAPI(
    title="MovieKG API — Automated Solver & Visual Verification",
    description="Runs the fixed coursework queries and dynamically solves Q1–Q5 for a selected film",
    version="1.3.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/")
def read_root():
    """Check whether the API service is online."""
    return {"message": "MovieKG API is running (Benchmark + Dynamic Movie Q1-Q5 Solver enabled)."}


@app.get("/api/questions")
def run_all_questions(
    corpus: bool = Query(True, description="Include the two supplementary 50-film corpus queries"),
    export: bool = Query(False, description="Save CSV and JSON results on the server"),
):
    """Run the fixed Cypher questions and return answer tables and evidence subgraphs."""
    qids = list(FORMAL_QUESTIONS.keys()) + (list(CORPUS_QUESTIONS.keys()) if corpus else [])
    result = kg_app.run_automated_questions(qids, export=export)
    return {"status": "success", "data": result}


@app.get("/api/questions/{question_id}")
def run_single_question(
    question_id: str,
    export: bool = Query(False, description="Save this question’s results as CSV and JSON"),
):
    """Run one fixed or corpus Cypher question and return its rows and evidence subgraph."""
    qid = question_id.strip().lower()
    if qid not in ALL_QUESTIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown question_id '{question_id}'. Valid options: {list(ALL_QUESTIONS.keys())}",
        )
    result = kg_app.run_automated_questions([qid], export=export)
    return {
        "status": "success",
        "data": {
            "database": result["database"],
            "executed_at_utc": result["executed_at_utc"],
            "export_dir": result["export_dir"],
            "question": result["questions"][qid],
        },
    }


@app.get("/api/solve/movie/{movie_id}")
def solve_for_movie(
    movie_id: str,
    companion_id: str | None = Query(None, description="Optional IMDb movie ID for the Q2 comparison"),
    actor_id: str | None = Query(None, description="Optional IMDb person ID for Q3"),
    export: bool = Query(False, description="Export the film-specific Q1–Q5 results as CSV and JSON"),
):
    """Solve Q1–Q5 for the selected IMDb movie and return their evidence subgraphs."""
    result = kg_app.solve_questions_for_movie(
        movie_id.strip(),
        companion_id=companion_id.strip() if companion_id else None,
        actor_id=actor_id.strip() if actor_id else None,
        export=export,
    )
    if result is None:
        raise HTTPException(status_code=404, detail=f"Movie '{movie_id}' not found.")
    return {"status": "success", "data": result}


@app.get("/api/person/{name}")
def get_person_movies(name: str):
    """Find a person's film credits by IMDb person ID or exact name."""
    movies = kg_app.get_movies_by_person(name)
    if movies:
        return {"status": "success", "data": movies}
    raise HTTPException(status_code=404, detail="No movies found for this person.")


@app.get("/api/work/{work_id:path}")
def get_work_movies(work_id: str):
    """Find accepted film adaptations for a literary-work ID."""
    movies = kg_app.get_movies_by_work(work_id)
    if movies:
        return {"status": "success", "data": movies}
    raise HTTPException(status_code=404, detail="No accepted film adaptations found for this work.")


@app.get("/api/movie/{title}")
def get_movie_info(title: str):
    """Search for films by title and return principal credits and linked literary works."""
    movies_data = kg_app.search_movies_fuzzy(title)
    if movies_data:
        return {"status": "success", "data": movies_data}
    raise HTTPException(status_code=404, detail=f"No movies found matching '{title}'")
