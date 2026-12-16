from .activity import router as activity
from .collections import router as collections
from .config import LearningSettings
from .favorites import router as favorites
from .service import create_service
from .trajectories import router as trajectories

app = create_service("Контентика · обучение", LearningSettings(), favorites, trajectories, collections, activity)
