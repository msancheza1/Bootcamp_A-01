import httpx

from tools.probar_make import check_response, sample


def test_make_probe_uses_canonical_payloads_and_synthetic_addresses():
    for scenario, kind, automatic, follow_up in (
        ('cliente', 'cotizacion', True, False),
        ('cliente-manual', 'cotizacion', False, False),
        ('recordatorio', 'recordatorio', True, True),
    ):
        event = sample(scenario)
        assert event['tipo'] == kind and event['automatica'] == automatic
        assert event['seguimiento_autorizado'] == follow_up and event['tratamiento_autorizado']
        assert event['email'].endswith('@example.com')
        assert len(event['event_id']) == len(event['cotizacion_id']) == 32
        assert ('A' if follow_up else None) == event['variante']
        assert 'baja_url' not in event
    assert len(sample('alertas')['event_id']) == 64


def test_make_probe_redacts_response_body_and_distinguishes_receipt():
    response = httpx.Response(400, text='Validation failed for 2 parameter(s). https://example.com/private-token')
    result = check_response(response, 'test-event')
    assert result['parametros_rechazados'] == 2 and 'private-token' not in repr(result)
    assert not check_response(httpx.Response(200, text='Accepted'), 'test-event')['procesado_en_escenario_de_prueba']
    assert check_response(httpx.Response(200, json={
        'event_id': 'test-event', 'modo': 'prueba', 'procesado': True,
    }), 'test-event')['procesado_en_escenario_de_prueba']
