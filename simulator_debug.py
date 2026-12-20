"""Affichage de diagnostic du constructeur de Simulator (version du ZIP)."""

from simulator import Simulator
from models import MapData


class SimulatorDebug:
    """Afficher les structures preparees par un simulateur existant."""

    def __init__(self, simulator: Simulator, data: MapData) -> None:
        self.sim = simulator
        self.data = data

    def print_zones(self) -> None:
        """Afficher les identifiants, types et capacites des zones."""
        print('\n=== ZONES ===')
        for i, name in enumerate(self.sim._names):
            zone = self.data.zones[name]
            print(f'{i}: {name} | type={zone.zone_type} | '
                  f'capacite={self.sim._zone_limit[i]}')

    def print_neighbors(self) -> None:
        """Afficher les voisins sous forme (id voisin, id connexion)."""
        print('\n=== NEIGHBORS (graphe brut) ===')
        number = {name: i for i, name in enumerate(self.sim._names)}
        neighbors: list[list[tuple[int, int]]] = [
            [] for _ in self.sim._names]
        for link, connection in enumerate(self.data.connections):
            first = number[connection.zone1]
            second = number[connection.zone2]
            neighbors[first].append((second, link))
            neighbors[second].append((first, link))
        for i, name in enumerate(self.sim._names):
            print(f'neighbors[{i}] ({name}) = {neighbors[i]}')

    def print_moves(self) -> None:
        """Afficher les mouvements precalcules, attente comprise."""
        print('\n=== MOVES / _moves ===')
        print('Tuple = (destination, duree, connexion, penalite)')
        for i, name in enumerate(self.sim._names):
            print(f'zone {i} ({name}) :')
            for move in self.sim._moves[i]:
                destination, _, _, _ = move
                print(f'  vers {self.sim._names[destination]} : {move}')
            print(f'  _moves[{i}] = {self.sim._moves[i]}')

    def print_links(self) -> None:
        """Afficher les connexions numerotees et leurs capacites."""
        print('\n=== LINKS ===')
        for link, connection in enumerate(self.data.connections):
            print(f'{link}: {connection.zone1} <-> {connection.zone2} | '
                  f'capacite={self.sim._link_capacity[link]}')

    def print_reachability(self) -> None:
        """Afficher si le depart est accessible depuis l'arrivee."""
        print('\n=== REACHABILITY ===')
        print(f'Arrivee : {self.sim._names[self.sim._end]}')
        print(f'Depart accessible : {self.sim._reachable_start}')

    def print_reservations(self) -> None:
        """Afficher les tables de reservation, vides juste apres __init__."""
        print('\n=== RESERVATIONS ===')
        for i, use in enumerate(self.sim._zone_use):
            print(f'zone {i} ({self.sim._names[i]}) : {use}')
        for i, use in enumerate(self.sim._link_use):
            print(f'connexion {i} : {use}')

    def print_all(self) -> None:
        """Afficher toutes les structures utiles du constructeur."""
        self.print_zones()
        self.print_neighbors()
        self.print_moves()
        self.print_links()
        self.print_reachability()
        self.print_reservations()
