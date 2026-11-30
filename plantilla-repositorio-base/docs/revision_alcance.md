# Revisión del alcance
Revisor: Alejandro Orrego (autorrevisión)
Fecha: 2026-12-01

- Hallazgo 1 (criterio 2): el MVP tenía 8 imprescindibles (máximo orientativo 5) y no cabía en las 10 h de construcción del presupuesto.
  Decisión: aceptado. Cambio: RF-04, RF-09 y RF-10 pasan a deseables; los imprescindibles quedan en RF-01, RF-02, RF-03, RF-05 y RF-06.

- Hallazgo 2 (criterio 2): RNF-04 no tenía ningún número, así que no se podía comprobar.
  Decisión: aceptado. Cambio: RNF-04 ahora exige 0 resultados al buscar la clave, el secreto y la URL firmada, igual que CA-24.

- Hallazgo 3 (criterio 3): la sección 3 apuntaba a un diagrama de secuencia en .drawio y el empaquetado estaba "pendiente", sin hito ni criterio para el contenedor.
  Decisión: aceptado. Cambio: se agregó docs/diagrama_arquitectura.png, RNF-06 con CA-27 y el hito H2 del contenedor.
