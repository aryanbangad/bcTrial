"""
adapter.py — Data Ingestion for the Drug-Disease Knowledge Graph
=================================================================
Reads raw_data.csv, validates through BioCypher (generating schema info),
and uploads Drug/Disease nodes, TREATS edges, and a schema_info node
into a Neo4j database.

The schema_info node is created via BioCypher's write_schema_info(as_node=True)
and enables BioChatter to understand the graph structure for Cypher generation.

Usage:
    python adapter.py
"""

import os
import json
import pandas as pd
from itertools import chain
from dotenv import load_dotenv
from biocypher import BioCypher
from neo4j import GraphDatabase

load_dotenv()  # reads .env file if present

# =============================================================================
# Neo4j Connection — loaded from environment variables
# =============================================================================
NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USERNAME = os.environ.get("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD", "password")
NEO4J_DATABASE = os.environ.get("NEO4J_DATABASE", "neo4j")


# =============================================================================
# DrugDiseaseAdapter
# =============================================================================
class DrugDiseaseAdapter:
    """
    Reads raw_data.csv and yields structured tuples for
    Drug nodes, Disease nodes, and TREATS edges.
    """

    def __init__(self, csv_path: str = "raw_data.csv"):
        self.df = pd.read_csv(csv_path)

    def get_drug_nodes(self):
        """Yield (node_id, label, properties) per unique drug."""
        seen = set()
        for _, row in self.df.iterrows():
            drug = row["drug_name"]
            if drug not in seen:
                seen.add(drug)
                yield (
                    drug.lower().replace(" ", "_"),
                    "Drug",
                    {"name": drug},
                )

    def get_disease_nodes(self):
        """Yield (node_id, label, properties) per unique disease."""
        seen = set()
        for _, row in self.df.iterrows():
            disease = row["disease_name"]
            if disease not in seen:
                seen.add(disease)
                yield (
                    disease.lower().replace(" ", "_"),
                    "Disease",
                    {"name": disease},
                )

    def get_edges(self):
        """Yield (edge_id, label, source_id, target_id, properties) per row."""
        for idx, row in self.df.iterrows():
            source_id = row["drug_name"].lower().replace(" ", "_")
            target_id = row["disease_name"].lower().replace(" ", "_")
            yield (
                f"treats_{idx}",
                "TREATS",
                source_id,
                target_id,
                {"mechanism": row["mechanism"]},
            )


# =============================================================================
# BioCypher Schema Info Generation
# =============================================================================
def generate_schema_info(adapter: DrugDiseaseAdapter) -> dict:
    """
    Run data through BioCypher offline to generate schema info.
    Returns the schema dictionary with graph metadata.
    """
    bc = BioCypher(schema_config_path="schema_config.yaml")

    # Feed data through BioCypher to register types (generators are consumed)
    print("[*] Running BioCypher schema validation …")
    bc.write_nodes(chain(adapter.get_drug_nodes(), adapter.get_disease_nodes()))
    bc.write_edges(adapter.get_edges())

    # Generate schema info (as_node=True creates the schema_info node in CSVs)
    print("[*] Generating schema info …")
    schema = bc.write_schema_info(as_node=True)
    print("[✓] Schema info generated.")
    return schema


# =============================================================================
# Upload to Neo4j
# =============================================================================
def upload_to_neo4j(adapter: DrugDiseaseAdapter, schema_info: dict) -> None:
    """
    Connect to Neo4j and upload all nodes, edges, and the schema_info
    node using Cypher MERGE statements (idempotent — safe to re-run).
    """
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USERNAME, NEO4J_PASSWORD))

    with driver.session(database=NEO4J_DATABASE) as session:
        # ----- Drug nodes -----
        print("[*] Uploading Drug nodes …")
        for node_id, label, props in adapter.get_drug_nodes():
            session.run(
                "MERGE (d:Drug {id: $id}) SET d.name = $name",
                id=node_id,
                name=props["name"],
            )

        # ----- Disease nodes -----
        print("[*] Uploading Disease nodes …")
        for node_id, label, props in adapter.get_disease_nodes():
            session.run(
                "MERGE (d:Disease {id: $id}) SET d.name = $name",
                id=node_id,
                name=props["name"],
            )

        # ----- TREATS edges -----
        print("[*] Uploading TREATS relationships …")
        for edge_id, label, src, tgt, props in adapter.get_edges():
            session.run(
                """
                MATCH (a:Drug {id: $src})
                MATCH (b:Disease {id: $tgt})
                MERGE (a)-[r:TREATS]->(b)
                SET r.mechanism = $mechanism
                """,
                src=src,
                tgt=tgt,
                mechanism=props["mechanism"],
            )

        # ----- Schema info node -----
        print("[*] Uploading schema_info node …")
        session.run(
            "MERGE (s:Schema_info {id: 'schema_info'}) "
            "SET s.schema_info = $schema_json",
            schema_json=json.dumps(schema_info),
        )

    driver.close()
    print("[✓] Upload complete — all nodes, edges, and schema info are in Neo4j.")


# =============================================================================
# Main Entry Point
# =============================================================================
if __name__ == "__main__":
    # 1. Create adapter
    adapter = DrugDiseaseAdapter(csv_path="raw_data.csv")

    # 2. Generate schema info via BioCypher (consumes one set of generators)
    schema_info = generate_schema_info(adapter)

    # 3. Upload everything to Neo4j (fresh adapter — generators are single-use)
    upload_to_neo4j(DrugDiseaseAdapter(csv_path="raw_data.csv"), schema_info)

