"""Detailfinder (Phase 3): findet Punkt- und Liniendetails im Hüllenmodell.

Noch nicht umgesetzt. Ablauf laut Plan:
1. Kandidaten über vergrösserte Bounding-Boxen, berührende Elemente zusätzlich
   über element_controller.get_elements_in_contact.
2. Raycasting in Cadwork (cast_ray_and_get_element_intersections) mit
   Strahlradius = Modelltoleranz, damit ungenaue Modelle mit Lücken gehen.
3. Liniendetails aus den Kontaktpunkten, Punktdetails dort, wo sich Enden
   mehrerer Liniendetails innerhalb der Toleranz treffen.
Referenz für die Logik: Hackathon-Projekt "find-the-connection".
"""
