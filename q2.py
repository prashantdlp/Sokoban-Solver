"""
Sokoban Solver using SAT (Boilerplate)
--------------------------------------
Instructions:
- Implement encoding of Sokoban into CNF.
- Use PySAT to solve the CNF and extract moves.
- Ensure constraints for player movement, box pushes, and goal conditions.

Grid Encoding:
- 'P' = Player
- 'B' = Box
- 'G' = Goal
- '#' = Wall
- '.' = Empty space
"""

from pysat.formula import CNF
from pysat.solvers import Solver

# Directions for movement
DIRS = {'U': (-1, 0), 'D': (1, 0), 'L': (0, -1), 'R': (0, 1)}

class SokobanEncoder:
    def __init__(self, grid, T):
        """
        Initialize encoder with grid and time limit.

        Args:
            grid (list[list[str]]): Sokoban grid.
            T (int): Max number of steps allowed.
        """
        self.grid = grid
        self.T = T
        self.N = len(grid)
        self.M = len(grid[0])

        self.goals = []
        self.boxes = []
        self.player_start = None

        # TODO: Parse grid to fill self.goals, self.boxes, self.player_start
        self._parse_grid()

        self.num_boxes = len(self.boxes)
        self.cnf = CNF()

    def _parse_grid(self):
        """Parse grid to find player, boxes, and goals."""
        # TODO: Implement parsing logic
        for i in range(self.N):
            for j in range(self.M):
                cell = self.grid[i][j]
                if cell == 'P':
                    self.player_start = (i, j)
                elif cell == 'B':
                    self.boxes.append((i, j))
                elif cell == 'G':
                    self.goals.append((i, j))

    # ---------------- Variable Encoding ----------------
    def var_player(self, x, y, t):
        """
        Variable ID for player at (x, y) at time t.
        """
        # TODO: Implement encoding scheme
        return 1 + (t*self.N*self.M) + (x*self.M + y)
        
    def var_box(self, b, x, y, t):
        """
        Variable ID for box b at (x, y) at time t.
        """
        # TODO: Implement encoding scheme    
        player_vars = (self.T + 1)*self.N*self.M
        return player_vars + 1 + ((b*(self.T+1) + t)*self.N*self.M) + (x*self.M + y)
    
    def var_push(self, b, x, y, dir, t):
        """
        Variable ID for pushing box b at (x, y) in direction dir at time t.
        """
        player_vars = (self.T + 1)*self.N*self.M
        box_vars = self.num_boxes*(self.T+1)*self.N*self.M
        offset = player_vars + box_vars
        return offset + 1 + ((((b*(self.T+1) + t)*self.N*self.M) + (x*self.M+y))*4 + dir)
    # ---------------- Encoding Logic ----------------
    def encode(self):
        """
        Build CNF constraints for Sokoban:
        - Initial state
        - Valid moves (player + box pushes)
        - Non-overlapping boxes
        - Goal condition at final timestep
        """
        # TODO: Add constraints for:
        # 1. Initial conditions
        x, y = self.player_start
        self.cnf.append([self.var_player(x, y, 0)])

        for i, (bx, by) in enumerate(self.boxes):
            self.cnf.append([self.var_box(i, bx, by, 0)])  
                  
        # 2. Player and box constraints
        """
        For now, let's not think about the boxes, just the player and the whole map. Now the player can be at any position on the
        whole map, but only at one of those. So we first enforce that the player is at one position at each timestamp. The same 
        goes for our boxes. Each box should only be at one position.
        """
        # For player:
        # The logic: p(x1, y1, t) v p(x2, y2, t) v ... v p(xn, yn, t) for all empty cells for all t in [0, T]
        # and then (-p(xi, yi, t) v -(pxj, pyj, t)) for all pairs of empty cells (i, j) for all t in [0, T]
        for t in range(self.T + 1):
            player_clauses = []
            for x in range(self.N):
                for y in range(self.M):
                    if self.grid[x][y] != '#':
                        player_clauses.append(self.var_player(x, y, t))
            self.cnf.append(player_clauses)
            for i in range(len(player_clauses)):
                for j in range(i+1, len(player_clauses)):
                    self.cnf.append([-player_clauses[i], -player_clauses[j]])

        # For box: Same logic as above
        for i, (bx, by) in enumerate(self.boxes):
            for t in range(self.T + 1):
                box_clauses = []
                for x in range(self.N):
                    for y in range(self.M):
                        if self.grid[x][y] != '#':
                            box_clauses.append(self.var_box(i, x, y, t))
                self.cnf.append(box_clauses)
                for p in range(len(box_clauses)):
                    for q in range(p+1, len(box_clauses)):
                        self.cnf.append([-box_clauses[p], -box_clauses[q]])

        # 3. Non-overlap constraints
        """
        Now all our boxes and the player are at only one position at each timestamp, but now we need to make sure that the player and 
        boxes do not overlap. So like done previously, iterate through the empty cells of the grid and add a clause that atmost one 
        of the player and boxes can be at that position.
        logic: for each box b, (-p(x, y, t) v -b(b, x, y, t)) and for each pair of boxes b1 and b2, (-b(b1, x, y, t) v -b(b2, x, y, t))
        """
        for t in range(self.T+1):
            for x in range(self.N):
                for y in range(self.M):
                    if self.grid[x][y] != '#':
                        for b in range(self.num_boxes):
                            self.cnf.append([-self.var_player(x, y, t), -self.var_box(b, x, y, t)])
                        for b1 in range(self.num_boxes):
                            for b2 in range(b1 + 1, self.num_boxes):
                                self.cnf.append([-self.var_box(b1, x, y, t), -self.var_box(b2, x, y, t)])
        # 4. Movements
        """
        Movements are the most complex part of the encoding. We'll do it multiple steps.
        """
        # a. Player only move to adjacent cells
        """
        Player can only move to adjacent clls. So for each position of the player at time t, we add a clause that at time t+1, the
        player can only be at one of the adjacent cells.
        """
        DIR_LIST = list(DIRS.values())
        for t in range(self.T):
            for x in range(self.N):
                for y in range(self.M):
                    if self.grid[x][y] != '#':
                        possible_moves_clauses = [self.var_player(x, y, t+1)]  # player is allowed to stay in the same position too
                        for (dx, dy) in DIR_LIST:
                            adj_x, adj_y = x + dx, y + dy
                            if 0 <= adj_x < self.N and 0 <= adj_y < self.M and self.grid[adj_x][adj_y] != '#':
                                possible_moves_clauses.append(self.var_player(adj_x, adj_y, t + 1))
                        # this uses the fact that if in a lause of cnf, only one negative literal and rest all positive, then its an
                        # a rule with the negative literal
                        clause = [-self.var_player(x, y, t)] + possible_moves_clauses
                        self.cnf.append(clause)

        
        # b. Box only move to adjacent cells only via pushes.
        """
        for each box b at some position q at time t, can only either stay at q or be moved to r = q + dir at time t+1 iff r is possible 
        by a valid push.
        """
        for b in range(self.num_boxes):
            for t in range(self.T):
                for x in range(self.N):
                    for y in range(self.M):
                        if self.grid[x][y] != '#':
                            possible_box_moves = [self.var_box(b, x, y, t+1)]   # box is allowed to stay in the same position
                            for (dx, dy) in DIR_LIST:
                                nxt_x, nxt_y = x + dx, y + dy
                                px, py = x - dx, y - dy # player must be here to push the box
                                if 0 <= nxt_x < self.N and 0 <= nxt_y < self.M and self.grid[nxt_x][nxt_y] != '#' and 0 <= px < self.N and 0 <= py < self.M and self.grid[px][py] != '#':
                                    possible_box_moves.append(self.var_box(b, nxt_x, nxt_y, t+1))
                            self.cnf.append([-self.var_box(b, x, y, t)] + possible_box_moves)

        # c. Push conditionality
        """
        Now we need to encode the push conditionalities. We'll take pair of three positions to deduce these.
        let p, q and r be three cells in a line, with p and q and q and r adjacent.
        """
        for t in range(self.T):
            for px in range(self.N):
                for py in range(self.M):
                    if(self.grid[px][py]!='#'):
                        for dir_idx, (dx, dy) in enumerate(DIR_LIST):
                            qx, qy = px + dx, py + dy
                            if 0 <= qx < self.N and 0 <= qy < self.M and self.grid[qx][qy] != '#':
                                rx, ry = qx + dx, qy + dy
                                if 0 <= rx < self.N and 0<= ry < self.M and self.grid[rx][ry] != '#':
                                    # For any box b, a push variable corresponds to pushing that box from q->r by player at p
                                    for b in range(self.num_boxes):
                                        push_var = self.var_push(b, qx, qy, dir_idx, t)
                                        # player should be at p at time t
                                        self.cnf.append([-push_var, self.var_player(px, py, t)])
                                        # player should be at q at time t + 1
                                        self.cnf.append([-push_var, self.var_player(qx, qy, t+1)])
                                        # box b at q at time t
                                        self.cnf.append([-push_var, self.var_box(b, qx, qy, t)])
                                        # box b at r at time t + 1
                                        self.cnf.append([-push_var, self.var_box(b, rx, ry, t+1)])
                                        # no other box at r at time t
                                        for b2 in range(self.num_boxes):
                                            if b2 != b:
                                                self.cnf.append([-push_var, -self.var_box(b2, rx, ry, t)])

                                        # If box b moved q->r between t and t+1, then box(b,q,t) AND box(b,r,t+1)) -> push_var
                                        self.cnf.append([-self.var_box(b, qx, qy, t), -self.var_box(b, rx, ry, t + 1), push_var])

                                        # If player was at p at t and moved to q at t+1 while box b was at q at t,that must mean a push
                                        self.cnf.append([-self.var_player(px, py, t), -self.var_box(b, qx, qy, t), -self.var_player(qx, qy, t + 1), push_var])


        # 5. Goal conditions
        """
        We check that at if at any time t, the number of boxes on goals is equal to the number of goals, then we are done.
        """
        for (gx, gy) in self.goals:
            clause = []
            for b in range(self.num_boxes):
                clause.append(self.var_box(b, gx, gy, self.T))
            self.cnf.append(clause)

        return self.cnf
        # 6. Other conditions

def decode(model, encoder):
    """
    Decode SAT model into list of moves ('U', 'D', 'L', 'R').
    
    Args:
        model (list[int]): Satisfying assignment from SAT solver.
        encoder (SokobanEncoder): Encoder object with grid info.

    Returns:
        list[str]: Sequence of moves.
    """
    N, M, T = encoder.N, encoder.M, encoder.T

    # TODO: Map player positions at each timestep to movement directions
    model = set(v for v in model if v > 0)
    player_positions = {}
    for t in range(T + 1):
        found = None
        for x in range(N):
            for y in range(M):
                if encoder.grid[x][y] != '#' and encoder.var_player(x, y, t) in model:
                    found = (x, y)
                    break
            if found:
                break
        if found:
            player_positions[t] = found
        else:
            raise ValueError(f"No player position found at time {t}")

    # Decode moves
    moves = []
    for t in range(1, T + 1):
        x1, y1 = player_positions[t - 1]
        x2, y2 = player_positions[t]
        if (x2, y2) == (x1 - 1, y1):
            moves.append('U')
        elif (x2, y2) == (x1 + 1, y1):
            moves.append('D')
        elif (x2, y2) == (x1, y1 - 1):
            moves.append('L')
        elif (x2, y2) == (x1, y1 + 1):
            moves.append('R')
        elif (x2, y2) == (x1, y1):
            continue  # skip no-move
        else:
            raise ValueError(f"Invalid move from {(x1, y1)} to {(x2, y2)} at time {t}")

    return moves


def solve_sokoban(grid, T):
    """
    DO NOT MODIFY THIS FUNCTION.

    Solve Sokoban using SAT encoding.

    Args:
        grid (list[list[str]]): Sokoban grid.
        T (int): Max number of steps allowed.

    Returns:
        list[str] or "unsat": Move sequence or unsatisfiable.
    """
    encoder = SokobanEncoder(grid, T)
    cnf = encoder.encode()

    with Solver(name='g3') as solver:
        solver.append_formula(cnf)
        if not solver.solve():
            return -1

        model = solver.get_model()
        if not model:
            return -1

        return decode(model, encoder)


