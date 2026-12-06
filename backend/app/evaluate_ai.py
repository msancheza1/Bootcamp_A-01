import argparse
import csv
import json
import os
from pathlib import Path

from sqlalchemy import select

from .ai import PROMPT_VERSION, predict
from .database import Session
from .import_data import TABLES

RUBRIC = (
    'Clasifica PQR: alta si existe un riesgo de seguridad o se reporta una falla con inmovilización; '
    'media si hay una queja de garantía, devolución, entrega o calidad sin riesgo explícito; '
    'baja si es una consulta informativa. Si faltan detalles para confirmar riesgo, no lo inventes. '
    'Redacta un borrador breve en español. No prometas fechas ni expongas datos personales.'
)


def evaluate(labels_path):
    if not os.getenv('GEMINI_API_KEY') or not os.getenv('GEMINI_MODEL'):
        raise ValueError('Configure una clave privada y el modelo de Gemini antes de evaluar')
    with labels_path.open(encoding='utf-8-sig', newline='') as file:
        rows = list(csv.DictReader(file))
    labels = {row['pqr_id']: row['urgencia_esperada'] for row in rows}
    history = TABLES['pqr']
    with Session() as session:
        cases = list(session.execute(select(history.c.pqr_id, history.c.tipo, history.c.canal)
                                     .order_by(history.c.pqr_id)))
    if len(labels) != len(rows) or set(labels) != {case.pqr_id for case in cases} or len(cases) != 10:
        raise ValueError('Ingrese exactamente una etiqueta para cada una de las diez PQR históricas')
    if any(value not in ('baja', 'media', 'alta') for value in labels.values()):
        raise ValueError('Las etiquetas válidas son baja, media y alta')
    results = []
    for case in cases:
        status, suggestion = predict(RUBRIC, {'tipo_pqr': case.tipo, 'canal': case.canal})
        results.append({'pqr_id': case.pqr_id, 'esperada': labels[case.pqr_id], 'estado': status,
                        'predicha': suggestion.urgency if suggestion else None})
    predicted = [row for row in results if row['predicha']]
    correct = sum(row['esperada'] == row['predicha'] for row in predicted)
    return {'modelo': os.getenv('GEMINI_MODEL'), 'prompt_version': PROMPT_VERSION, 'casos': len(results),
            'respondidas': len(predicted), 'correctas': correct,
            'exactitud_casos_respondidos': correct / len(predicted) if predicted else None,
            'exactitud_total': correct / len(results) if predicted else None, 'resultados': results}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('labels', type=Path)
    arguments = parser.parse_args()
    try:
        print(json.dumps(evaluate(arguments.labels), ensure_ascii=False, indent=2))
    except (OSError, KeyError, ValueError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
