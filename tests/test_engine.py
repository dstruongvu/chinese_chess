import unittest
from game.engine import XiangqiGame,INITIAL_BOARD,side_of

class EngineTests(unittest.TestCase):
    def setUp(self): self.g=XiangqiGame()
    def test_initial_position(self):
        self.assertEqual(self.g.board,INITIAL_BOARD)
        self.assertGreater(len(self.g.all_legal_moves("red")),0)
    def test_soldier_forward(self):
        self.assertIn((5,0),self.g.legal_moves_from(6,0))
        self.assertNotIn((6,1),self.g.legal_moves_from(6,0))
    def test_turn_and_undo(self):
        self.assertTrue(self.g.move((6,0),(5,0))[0])
        self.assertEqual(self.g.turn,"black")
        self.assertTrue(self.g.undo())
        self.assertEqual(self.g.turn,"red")
        self.assertEqual(self.g.board,INITIAL_BOARD)
    def test_wrong_side_cannot_move(self):
        self.assertFalse(self.g.move((3,0),(4,0))[0])
    def test_horse_leg_block(self):
        self.g.board=[list(".........") for _ in range(10)]
        self.g.board[9][4]="K"; self.g.board[0][4]="k"
        self.g.board[5][4]="H"; self.g.board[4][4]="P"
        self.assertNotIn((3,3),self.g.pseudo_moves(5,4))
    def test_side_detection(self):
        self.assertEqual(side_of("K"),"red")
        self.assertEqual(side_of("k"),"black")
        self.assertIsNone(side_of("."))
if __name__=="__main__": unittest.main()
