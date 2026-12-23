"""Evaluate final-point planning and conditional robber denial with fast closing search."""
from .goal_finalpoint import Candidate as Finish
from .goal_block import Candidate as Block
from .goal_finals import Candidate as Finals


class Candidate(Finish, Block, Finals):
    pass
