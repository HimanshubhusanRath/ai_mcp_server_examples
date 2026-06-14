import json
import logging
from datetime import datetime, timezone, timedelta

from mcp.server.fastmcp import FastMCP

from mcp_tools_resources_prompts_example.config import DEFAULT_PATIENT_ID, POSTGRES_DSN

try:
	import psycopg
except Exception:  # pragma: no cover - optional dependency
	psycopg = None


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("healthcare-mcp-server")

mcp = FastMCP("MCP Healthcare Platform POC")


DEMO_PATIENTS = {
	"P-1001": {
		"patient_id": "P-1001",
		"name": "Ananya Rao",
		"age": 58,
		"conditions": ["COPD", "Sleep Apnea"],
		"care_plan": {
			"therapy_device": "CPAP",
			"target_adherence_hours": 4,
			"prescribed_nightly": True
		}
	},
	"P-1002": {
		"patient_id": "P-1002",
		"name": "Rahul Menon",
		"age": 63,
		"conditions": ["Heart Failure"],
		"care_plan": {
			"therapy_device": "Remote Cardiac Monitor",
			"target_adherence_hours": 6,
			"prescribed_nightly": False
		}
	},
}


DEMO_DEVICE_STREAM = {
	"P-1001": {
		"window_hours": 24,
		"therapy_hours": 5.8,
		"mask_leak_lpm": 10.4,
		"ahi": 2.1,
		"last_sync_utc": "2026-06-14T02:10:00Z",
	},
	"P-1002": {
		"window_hours": 24,
		"therapy_hours": 3.2,
		"arrhythmia_events": 1,
		"resting_hr": 82,
		"last_sync_utc": "2026-06-14T02:08:00Z",
	},
}


def _utc_now() -> str:
	return datetime.now(timezone.utc).isoformat()


def _load_patient_profile(patient_id: str) -> dict:
	if POSTGRES_DSN and psycopg:
		try:
			with psycopg.connect(POSTGRES_DSN) as conn:
				with conn.cursor() as cur:
					cur.execute(
						"""
						SELECT patient_id, full_name, age, conditions_json, therapy_json
						FROM patient_profiles
						WHERE patient_id = %s
						""",
						(patient_id,),
					)
					row = cur.fetchone()
					if row:
						return {
							"patient_id": row[0],
							"name": row[1],
							"age": row[2],
							"conditions": row[3],
							"care_plan": row[4],
						}
		except Exception as exc:
			logger.warning("PostgreSQL profile lookup failed. Falling back to demo data. error=%s", exc)

	return DEMO_PATIENTS.get(patient_id, {})


def _load_device_data(patient_id: str, hours: int) -> dict:
	if POSTGRES_DSN and psycopg:
		try:
			with psycopg.connect(POSTGRES_DSN) as conn:
				with conn.cursor() as cur:
					cur.execute(
						"""
						SELECT observed_hours,
							   therapy_hours,
							   metric_a,
							   metric_b,
							   captured_at_utc
						FROM patient_device_latest
						WHERE patient_id = %s AND observed_hours = %s
						""",
						(patient_id, hours),
					)
					row = cur.fetchone()
					if row:
						return {
							"window_hours": row[0],
							"therapy_hours": row[1],
							"metric_a": row[2],
							"metric_b": row[3],
							"last_sync_utc": row[4].isoformat() if hasattr(row[4], "isoformat") else str(row[4]),
						}
		except Exception as exc:
			logger.warning("PostgreSQL device lookup failed. Falling back to demo data. error=%s", exc)

	base = DEMO_DEVICE_STREAM.get(patient_id, {})
	if not base:
		return {}
	updated = dict(base)
	updated["window_hours"] = hours
	return updated


@mcp.tool()
def get_patient_summary(patient_id: str = DEFAULT_PATIENT_ID) -> dict:
	"""Return demographic and therapy profile summary for one patient."""
	profile = _load_patient_profile(patient_id)
	if not profile:
		return {"error": f"Patient '{patient_id}' not found"}

	result = {
		"patient_id": profile["patient_id"],
		"name": profile["name"],
		"age": profile["age"],
		"conditions": profile["conditions"],
		"therapy": profile["care_plan"],
		"source": "postgresql" if POSTGRES_DSN and psycopg else "demo-memory",
		"generated_at_utc": _utc_now(),
	}
	logger.info("get_patient_summary(%s) -> %s", patient_id, result)
	return result


@mcp.tool()
def get_device_data(patient_id: str = DEFAULT_PATIENT_ID, hours: int = 24) -> dict:
	"""Return latest remote-device telemetry used for adherence checks."""
	profile = _load_patient_profile(patient_id)
	if not profile:
		return {"error": f"Patient '{patient_id}' not found"}

	device = _load_device_data(patient_id, hours)
	if not device:
		return {"error": f"No device data available for patient '{patient_id}'"}

	target = profile.get("care_plan", {}).get("target_adherence_hours", 4)
	therapy_hours = device.get("therapy_hours", 0)

	result = {
		"patient_id": patient_id,
		"window_hours": hours,
		"therapy_hours": therapy_hours,
		"adherence_ratio": round(therapy_hours / target, 2) if target else None,
		"target_adherence_hours": target,
		"raw_device_payload": device,
		"generated_at_utc": _utc_now(),
	}
	logger.info("get_device_data(%s, %s) -> %s", patient_id, hours, result)
	return result


@mcp.resource("patient://profile")
def patient_profile_resource() -> str:
	"""Static URI resource with the default patient profile."""
	profile = _load_patient_profile(DEFAULT_PATIENT_ID)
	return json.dumps(profile, indent=2)


@mcp.resource("patient://therapy")
def patient_therapy_resource() -> str:
	"""Static URI resource with current therapy configuration and latest telemetry."""
	profile = _load_patient_profile(DEFAULT_PATIENT_ID)
	device = _load_device_data(DEFAULT_PATIENT_ID, 24)
	payload = {
		"patient_id": DEFAULT_PATIENT_ID,
		"therapy_plan": profile.get("care_plan", {}),
		"latest_device_data": device,
		"generated_at_utc": _utc_now(),
	}
	return json.dumps(payload, indent=2)


@mcp.prompt(name="compliance_summary")
def compliance_summary(patient_id: str = DEFAULT_PATIENT_ID) -> str:
	"""Generate a clinical-style compliance summary instruction for an LLM."""
	seven_days_ago = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
	return (
		"Create a concise compliance summary using patient context from patient://profile "
		"and therapy context from patient://therapy. Include trends since "
		f"{seven_days_ago}, highlight risk flags, and recommend next follow-up actions "
		f"for patient {patient_id}."
	)


@mcp.tool()
def health_check() -> dict:
	"""Simple service health endpoint."""
	return {
		"status": "ok",
		"server": "MCP Healthcare Platform POC",
		"postgres_enabled": bool(POSTGRES_DSN),
		"psycopg_available": bool(psycopg),
	}


if __name__ == "__main__":
	mcp.run(transport="sse")
