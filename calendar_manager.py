from datetime import datetime, timedelta
from typing import List, Optional
import json

class Event:
    """Classe représentant un événement du calendrier"""
    
    def __init__(self, title: str, start: datetime, end: datetime, 
                 description: str = "", location: str = "", event_id: int = None):
        self.title = title
        self.start = start
        self.end = end
        self.description = description
        self.location = location
        self.id = event_id if event_id else id(self)
    
    def to_dict(self):
        """Convertit l'événement en dictionnaire pour JSON"""
        return {
            'id': self.id,
            'title': self.title,
            'start': self.start.isoformat(),
            'end': self.end.isoformat(),
            'description': self.description,
            'location': self.location
        }
    
    @staticmethod
    def from_dict(data):
        """Crée un événement depuis un dictionnaire"""
        return Event(
            title=data['title'],
            start=datetime.fromisoformat(data['start']),
            end=datetime.fromisoformat(data['end']),
            description=data.get('description', ''),
            location=data.get('location', ''),
            event_id=data.get('id')
        )
    
    def __str__(self) -> str:
        return f"{self.title} - {self.start.strftime('%d/%m/%Y %H:%M')} à {self.end.strftime('%H:%M')}"


class Calendar:
    """Classe principale pour gérer le calendrier et ses événements"""
    
    def __init__(self, name: str = "Mon Calendrier"):
        self.name = name
        self.events: List[Event] = []
    
    def add_event(self, event: Event) -> bool:
        """Ajoute un événement au calendrier"""
        if event.start >= event.end:
            raise ValueError("La date de début doit être avant la date de fin")
        
        self.events.append(event)
        # Trie les événements par date de début pour que l'affichage soit ordonné
        self.events.sort(key=lambda e: e.start)
        return True
    
    def remove_event(self, event_id: int) -> bool:
        """Supprime un événement par son ID"""
        for i, event in enumerate(self.events):
            if event.id == event_id:
                del self.events[i]
                return True
        return False
    
    def get_all_events(self) -> List[Event]:
        """Récupère tous les événements"""
        return self.events
    
    def get_event_by_id(self, event_id: int) -> Optional[Event]:
        """Récupère un événement par son ID"""
        for event in self.events:
            if event.id == event_id:
                return event
        return None
    
    def get_upcoming_events(self, limit: int = 5) -> List[Event]:
        """
        Récupère les prochains événements à venir (à partir de maintenant).
        :param limit: Nombre maximum d'événements à retourner
        """
        now = datetime.now()
        # Filtre : on garde ceux qui commencent dans le futur ou sont en cours
        upcoming = [e for e in self.events if e.end >= now]
        # On retourne seulement les 'limit' premiers
        return upcoming[:limit]

    def to_json(self) -> str:
        """Exporte le calendrier en JSON"""
        return json.dumps([e.to_dict() for e in self.events], indent=2)
