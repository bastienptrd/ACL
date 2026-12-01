class MemoireCarte:
    """Cases que le joueur a déjà vues : elles restent faiblement visibles (carte mentale)"""

    def __init__(self, tailleX: int, tailleY: int) -> None:
        self.__tailleX = tailleX
        self.__tailleY = tailleY
        self.__vues = [[False] * tailleY for _ in range(tailleX)]
        self.__nombreVues = 0

    def marquer(self, cases) -> None:
        for x, y in cases:
            if 0 <= x < self.__tailleX and 0 <= y < self.__tailleY and not self.__vues[x][y]:
                self.__vues[x][y] = True
                self.__nombreVues += 1

    def estVue(self, x: int, y: int) -> bool:
        return 0 <= x < self.__tailleX and 0 <= y < self.__tailleY and self.__vues[x][y]

    def proportionVue(self) -> float:
        return self.__nombreVues / (self.__tailleX * self.__tailleY)
