from copy import deepcopy

ROWS, COLS = 10, 9
INITIAL_BOARD = [
    list("rheakaehr"), list("........."), list(".c.....c."),
    list("p.p.p.p.p"), list("........."), list("........."),
    list("P.P.P.P.P"), list(".C.....C."), list("........."),
    list("RHEAKAEHR"),
]
PIECE_NAMES = {
    "K":"帥", "A":"仕", "E":"相", "H":"傌", "R":"俥", "C":"炮", "P":"兵",
    "k":"將", "a":"士", "e":"象", "h":"馬", "r":"車", "c":"砲", "p":"卒",
}

def side_of(piece):
    if piece == ".": return None
    return "red" if piece.isupper() else "black"

def other(side):
    return "black" if side == "red" else "red"

class XiangqiGame:
    def __init__(self):
        self.reset()

    def reset(self):
        self.board = deepcopy(INITIAL_BOARD)
        self.turn = "red"
        self.history = []
        self.last_move = None
        self.result = None

    @staticmethod
    def inside(r, c):
        return 0 <= r < ROWS and 0 <= c < COLS

    @staticmethod
    def palace(side, r, c):
        return 3 <= c <= 5 and ((7 <= r <= 9) if side == "red" else (0 <= r <= 2))

    @staticmethod
    def crossed(side, r):
        return r <= 4 if side == "red" else r >= 5

    def find_king(self, side):
        king = "K" if side == "red" else "k"
        for r in range(10):
            for c in range(9):
                if self.board[r][c] == king: return (r, c)
        return None

    def _add(self, out, side, r, c):
        if not self.inside(r, c): return
        target = self.board[r][c]
        if target == "." or side_of(target) != side:
            out.append((r, c))

    def pseudo_moves(self, r, c):
        p = self.board[r][c]
        if p == ".": return []
        side, kind, out = side_of(p), p.upper(), []
        if kind == "K":
            for dr, dc in ((1,0),(-1,0),(0,1),(0,-1)):
                nr, nc = r+dr, c+dc
                if self.inside(nr,nc) and self.palace(side,nr,nc):
                    self._add(out,side,nr,nc)
            # Flying general capture.
            step = -1 if side == "red" else 1
            nr = r + step
            while self.inside(nr,c):
                target = self.board[nr][c]
                if target != ".":
                    if target == ("k" if side == "red" else "K"): out.append((nr,c))
                    break
                nr += step
        elif kind == "A":
            for dr,dc in ((1,1),(1,-1),(-1,1),(-1,-1)):
                nr,nc=r+dr,c+dc
                if self.inside(nr,nc) and self.palace(side,nr,nc): self._add(out,side,nr,nc)
        elif kind == "E":
            for dr,dc in ((2,2),(2,-2),(-2,2),(-2,-2)):
                nr,nc=r+dr,c+dc
                if not self.inside(nr,nc): continue
                if (side=="red" and nr<5) or (side=="black" and nr>4): continue
                if self.board[r+dr//2][c+dc//2] == ".": self._add(out,side,nr,nc)
        elif kind == "H":
            steps = [(-2,-1,-1,0),(-2,1,-1,0),(2,-1,1,0),(2,1,1,0),
                     (-1,-2,0,-1),(1,-2,0,-1),(-1,2,0,1),(1,2,0,1)]
            for dr,dc,lr,lc in steps:
                nr,nc=r+dr,c+dc
                if self.inside(nr,nc) and self.board[r+lr][c+lc]==".": self._add(out,side,nr,nc)
        elif kind in ("R","C"):
            for dr,dc in ((1,0),(-1,0),(0,1),(0,-1)):
                nr,nc=r+dr,c+dc
                screen=False
                while self.inside(nr,nc):
                    target=self.board[nr][nc]
                    if kind=="R":
                        if target==".": out.append((nr,nc))
                        else:
                            if side_of(target)!=side: out.append((nr,nc))
                            break
                    elif not screen:
                        if target==".": out.append((nr,nc))
                        else: screen=True
                    elif target!=".":
                        if side_of(target)!=side: out.append((nr,nc))
                        break
                    nr+=dr; nc+=dc
        elif kind == "P":
            dr=-1 if side=="red" else 1
            if self.inside(r+dr,c): self._add(out,side,r+dr,c)
            if self.crossed(side,r):
                for dc in (-1,1):
                    if self.inside(r,c+dc): self._add(out,side,r,c+dc)
        return out

    def is_square_attacked(self, square, by_side):
        for r in range(10):
            for c in range(9):
                if side_of(self.board[r][c]) == by_side and square in self.pseudo_moves(r,c):
                    return True
        return False

    def in_check(self, side):
        king=self.find_king(side)
        return king is None or self.is_square_attacked(king,other(side))

    def legal_moves_from(self,r,c):
        piece=self.board[r][c]
        side=side_of(piece)
        if side is None: return []
        legal=[]
        for nr,nc in self.pseudo_moves(r,c):
            captured=self.board[nr][nc]
            self.board[nr][nc]=piece
            self.board[r][c]="."
            safe=not self.in_check(side)
            self.board[r][c]=piece
            self.board[nr][nc]=captured
            if safe: legal.append((nr,nc))
        return legal

    def all_legal_moves(self, side=None):
        side=side or self.turn
        return [((r,c),(nr,nc)) for r in range(10) for c in range(9)
                if side_of(self.board[r][c])==side
                for nr,nc in self.legal_moves_from(r,c)]

    def move(self,start,end):
        if self.result: return False,"The game has ended."
        sr,sc=start; er,ec=end
        if not (self.inside(sr,sc) and self.inside(er,ec)): return False,"Outside board."
        if side_of(self.board[sr][sc]) != self.turn: return False,"Select your own piece."
        if end not in self.legal_moves_from(sr,sc): return False,"Illegal move."
        self.history.append((deepcopy(self.board),self.turn,self.last_move,self.result))
        self.board[er][ec]=self.board[sr][sc]; self.board[sr][sc]="."
        self.last_move=(start,end)
        self.turn=other(self.turn)
        if self.find_king(self.turn) is None:
            self.result=other(self.turn)
            return True,"King captured."
        if not self.all_legal_moves(self.turn):
            self.result=other(self.turn)
            return True,"No legal moves — game over."
        return True,"Check!" if self.in_check(self.turn) else "Move completed."

    def undo(self):
        if not self.history: return False
        self.board,self.turn,self.last_move,self.result=self.history.pop()
        return True

    def status_text(self):
        if self.result: return f"{self.result.title()} wins!"
        return f"{self.turn.title()} to move" + (" — CHECK!" if self.in_check(self.turn) else "")
