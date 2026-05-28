import time
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import List
from src.readiness.profiler import DataProfile
from src.readiness.intent import IntentSpec
from src.readiness.agents.subagents import Finding
from src.readiness.agents.subagents.pii_scanner import run_pii_scanner
from src.readiness.agents.subagents.schema_validator import run_schema_validator
from src.readiness.agents.subagents.completeness_checker import run_completeness_checker
from src.readiness.agents.subagents.format_validator import run_format_validator
from src.readiness.agents.subagents.duplicate_detector import run_duplicate_detector
from src.readiness.agents.subagents.anomaly_scanner import run_anomaly_scanner

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [%(levelname)s] %(message)s")
logger = logging.getLogger("Coordinator")

def coordinate_scans(profile: DataProfile, intent: IntentSpec) -> List[Finding]:
    logger.info("=== Starting pre-migration data scan coordination ===")
    logger.info(f"Target System: {intent.target_system or 'Default'}")
    logger.info(f"Use Case: {intent.use_case or 'Default'}")
    
    # Check which checks are skipped
    skipped = intent.skip_checks or []
    logger.info(f"Skipped checks: {skipped}")
    
    # Prepare active scanners
    tasks = []
    
    if "pii" not in skipped:
        tasks.append(("pii_scanner", run_pii_scanner))
    else:
        logger.info("[SKIP] pii_scanner is skipped by intent.")
        
    if "schema" not in skipped:
        tasks.append(("schema_validator", run_schema_validator))
    else:
        logger.info("[SKIP] schema_validator is skipped by intent.")
        
    if "completeness" not in skipped:
        tasks.append(("completeness_checker", run_completeness_checker))
    else:
        logger.info("[SKIP] completeness_checker is skipped by intent.")
        
    if "format" not in skipped:
        tasks.append(("format_validator", run_format_validator))
    else:
        logger.info("[SKIP] format_validator is skipped by intent.")
        
    if "duplicates" not in skipped:
        tasks.append(("duplicate_detector", run_duplicate_detector))
    else:
        logger.info("[SKIP] duplicate_detector is skipped by intent.")
        
    if "anomalies" not in skipped:
        tasks.append(("anomaly_scanner", run_anomaly_scanner))
    else:
        logger.info("[SKIP] anomaly_scanner is skipped by intent.")

    all_findings = []
    start_time = time.time()
    
    # Dispatch parallel subagents via ThreadPoolExecutor
    logger.info(f"Dispatching {len(tasks)} subagents in parallel...")
    
    with ThreadPoolExecutor(max_workers=len(tasks)) as executor:
        # Submit all tasks
        futures = {
            executor.submit(run_fn, profile, intent): name
            for name, run_fn in tasks
        }
        
        # Collect results
        for future in futures:
            name = futures[future]
            try:
                findings = future.result()
                logger.info(f"[COLLECT] {name} completed successfully. Found {len(findings)} issues.")
                all_findings.extend(findings)
            except Exception as e:
                logger.error(f"[ERROR] Subagent {name} failed with error: {e}")
                
    elapsed = time.time() - start_time
    logger.info(f"=== Coordination complete. Total findings: {len(all_findings)}. Time elapsed: {elapsed:.2f}s ===")
    return all_findings
