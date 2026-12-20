"""Literature graph API routes and exports."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import db_write_guard, get_db
from ..models import GraphCluster, utcnow
from ..security import current_user
from ..services import graph as graph_svc
from ..services.errors import AppError
from .deps import project_or_404

router = APIRouter(tags=["graph"], dependencies=[Depends(current_user)])


class ClusterRenameIn(BaseModel):
    label: str = Field(min_length=1, max_length=200)


@router.get("/projects/{project_id}/graph")
def get_graph(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    return graph_svc.read_graph(db, project_id)


@router.post("/projects/{project_id}/graph/build")
def build_graph(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    return graph_svc.build_graph(db, project_id)


@router.patch("/graph/clusters/{cluster_id}")
def rename_cluster(cluster_id: int, body: ClusterRenameIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    c = db.get(GraphCluster, cluster_id)
    if not c:
        raise AppError(404, "CLUSTER_NOT_FOUND", "Cluster not found.")
    with db_write_guard():
        c.label = body.label.strip()
        c.updated_at = utcnow()
        db.commit()
    return {"id": c.id, "label": c.label, "color": c.color}


@router.get("/projects/{project_id}/graph/export.graphml", response_class=PlainTextResponse)
def export_graphml(project_id: int, db: Session = Depends(get_db)) -> PlainTextResponse:
    project_or_404(db, project_id)
    return PlainTextResponse(graph_svc.export_graphml(graph_svc.read_graph(db, project_id)), media_type="application/xml")


@router.get("/projects/{project_id}/graph/export.csv", response_class=PlainTextResponse)
def export_csv(project_id: int, db: Session = Depends(get_db)) -> PlainTextResponse:
    project_or_404(db, project_id)
    return PlainTextResponse(graph_svc.export_edges_csv(graph_svc.read_graph(db, project_id)), media_type="text/csv")


@router.get("/projects/{project_id}/graph/export.bib", response_class=PlainTextResponse)
def export_bib(project_id: int, db: Session = Depends(get_db)) -> PlainTextResponse:
    project_or_404(db, project_id)
    return PlainTextResponse(graph_svc.export_bibtex(db, project_id), media_type="application/x-bibtex")
