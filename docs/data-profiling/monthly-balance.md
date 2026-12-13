# CAMMESA Balance Mensual — perfilado del archivo original

Este perfil corresponde al archivo local `Balance Mensual.xlsx` de CAMMESA, identificado como **CAM-003** en el [catálogo](../data-sources.md). Es una ampliación opcional hasta Core; no se suma al dataset de demanda horaria provincial del MVP. Para reproducir el inventario:

```powershell
uv run --locked python scripts/profile_monthly_balance.py --file "<ruta>/Balance Mensual.xlsx"
```

El archivo original se conserva fuera de Git. SHA-256 del ejemplar analizado: `f847df73b84db1d54f8b9b23bbf1a4e7f05ce73624723d0eaa4c2307da330572` (55.977 bytes). Otro hash exige repetir el perfilado; los resultados siguientes no se extrapolan automáticamente.

## Estructura y cobertura

| Propiedad | Resultado observado |
| --- | --- |
| Hoja | Una: `BALANCE` |
| Título y unidad | `BALANCE TOTAL PASO MENSUAL` en A1; `Unidad: GWh` en A2 |
| Dimensión declarada por Excel | 507 filas × 143 columnas; incluye formato de celdas vacías |
| Celdas con contenido | Filas 1, 2 y 4–17; columnas A–AV |
| Encabezados | Fila 4: `BALANCE`, `TIPO` y 46 fechas de primer día de mes |
| Período | Enero de 2023 a octubre de 2026, 46 meses consecutivos |
| Estructura | Ancha: una fila por concepto y una columna por mes; se pasa a formato largo |
| Celdas de datos | 598 = 13 conceptos × 46 meses; 506 componentes y 92 totales |
| Fórmulas | 92, todas en las dos filas de totales; caché numérica disponible |
| Celdas combinadas | Ninguna |
| Nulos en el rango de datos | Ninguno; no se convierten faltantes futuros a cero |
| Ceros y negativos en componentes | Un cero en `Exportacion`; ningún negativo en este archivo |

Los encabezados temporales son fechas Excel. Las celdas de componentes son números; los totales contienen `SUM` y un valor calculado guardado en el archivo. El formato visual `#,##0` no expresa toda la precisión de los valores subyacentes. El extractor conserva la representación numérica mediante `Decimal(str(valor))` y PostgreSQL `NUMERIC`; no redondea a enteros.

## Diccionario de conceptos

| Sección de la fuente | Filas | Componentes | Total calculado |
| --- | --- | --- | --- |
| `DEMANDA` | 5–11 | Distribuidor; Gran Usuario; Exportacion; Bombeo; Consumos Internos; Perdidas | `TOTAL DEMANDA` en fila 11 |
| `OFERTA` | 12–17 | Térmica; Nuclear; Renovable (Ley 27 191); Hidráulica; Importacion | `TOTAL GENERACION` en fila 17 |

El nombre `TOTAL GENERACION` es el rótulo del Excel, pero su fórmula incluye **Importacion**. Para evitar una interpretación incorrecta, el modelo identifica ese conjunto como `OFERTA`. Exportacion pertenece al lado `DEMANDA` según la fuente. Estas categorías no representan provincias ni permiten asignar valores a jurisdicciones.

La granularidad de cada componente es **mes × lado del balance × concepto**, en GWh. No se combinan los totales con sus componentes al agregar; el pipeline conserva las dos filas calculadas sólo en Staging para reconciliar el archivo. Una cantidad de filas en Core menor que en Staging es esperable por esa exclusión, no una pérdida de datos de componentes.

## Calidad y conciliación

- No hay períodos duplicados ni saltos entre los 46 meses; los rótulos de conceptos se mantienen en filas fijas. Cualquier cambio futuro de nombres o posiciones exige revisar el contrato del extractor.
- Cada una de las 92 celdas de total coincide con la suma de sus componentes: diferencia absoluta máxima observada de `0,00000000000301 GWh`, atribuible a la representación numérica del libro.
- La suma de `DEMANDA` y la de `OFERTA` por mes difieren como máximo `0,00000000000879 GWh` en el ejemplar analizado. El validador acepta hasta `0,000001 GWh` de diferencia; supera ampliamente el ruido observado y rechaza balances materialmente distintos.
- No se detectaron valores especiales, celdas de error, celdas de datos vacías ni negativos. El esquema **permite** negativos válidos en archivos futuros: no se aplica una restricción artificial de no negatividad.
- El archivo no incluye geografía ni una semántica que permita repartir GWh mensuales por día u hora. Tampoco es seguro comparar directamente su `TOTAL DEMANDA` con la suma de las 22 series provinciales de la otra fuente: cobertura y conceptos deben reconciliarse primero.

El [diseño e instrucciones del pipeline](../monthly-balance-pipeline.md) documentan tablas, trazabilidad, pruebas y resultados de la ejecución real.
