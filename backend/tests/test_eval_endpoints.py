from app.routers import eval as eval_router


def test_eval_endpoints_exact_contract(client, monkeypatch):
    def mock_list_ndr(self, *, status="open", page=1, per_page=50, awb=None, api_key_override=None):
        return {
            "data": [{
                "ndr_id": "NDR_EVAL_1",
                "awb": awb,
                "brand": "boAt",
                "reason_code": "COD_NOT_READY",
                "courier_remark": "No cash",
                "attempt_no": 1,
                "payment_mode": "COD",
                "cod_amount": 499,
                "customer": {"name": "Kiran", "phone": "9899999999", "preferred_language": "en"},
                "address": {"line1": "12 Park St", "city": "Mumbai", "pincode": "400001"},
                "items": [],
            }],
            "next_page": None,
        }

    def mock_prepaid(self, awb, *, idempotency_key, api_key_override=None):
        return {
            "awb": awb,
            "status": "NDR",
            "payment_mode": "PREPAID_PENDING",
            "payment_link": f"https://pay.dellivery.example/{awb}",
        }

    monkeypatch.setattr("app.services.tms_client.TMSClient.list_ndr_events", mock_list_ndr)
    monkeypatch.setattr("app.services.tms_client.TMSClient.switch_to_prepaid", mock_prepaid)

    start_res = client.post("/api/eval/conversations", json={"awb": "DLVEVAL001", "tms_api_key": "sandbox-key-123"})
    assert start_res.status_code == 200
    body = start_res.json()
    assert "conversation_id" in body
    assert isinstance(body["messages"], list) and len(body["messages"]) == 1
    assert "text" in body["messages"][0]

    conv_id = body["conversation_id"]
    turn_res = client.post(f"/api/eval/conversations/{conv_id}/messages", json={"text": "Yes please send the online payment link"})
    assert turn_res.status_code == 200
    turn_body = turn_res.json()
    assert isinstance(turn_body["messages"], list) and len(turn_body["messages"]) >= 1
    assert "https://pay.dellivery.example/DLVEVAL001" in turn_body["messages"][0]["text"]
