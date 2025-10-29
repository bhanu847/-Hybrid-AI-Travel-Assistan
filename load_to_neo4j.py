import json
from neo4j import GraphDatabase
from tqdm import tqdm
import config

DATA_FILE = "vietnam_travel_dataset.json"

driver = GraphDatabase.driver(config.NEO4J_URI, auth=(config.NEO4J_USER, config.NEO4J_PASSWORD))

def create_constraints(tx):
    # Create a uniqueness constraint on the 'id' of the 'Entity' node label
    tx.run("CREATE CONSTRAINT IF NOT EXISTS FOR (n:Entity) REQUIRE n.id IS UNIQUE")

def upsert_node(tx, node):
    # Dynamically set the node labels (adding :Entity to each node)
    labels = [node.get("type", "Unknown"), "Entity"]
    label_cypher = ":" + ":".join(labels)
    
    # Store only relevant properties to avoid excessive data
    props = {k: v for k, v in node.items() if k not in ("connections",)}  # Avoid nested connections
    # Add essential properties that might be used in queries and embeddings
    if "name" in props and "description" in props:
        props["description"] = props["description"][:400]  # Limiting description length for optimization
    
    # Upsert the node into Neo4j with the specified labels and properties
    tx.run(
        f"MERGE (n{label_cypher} {{id: $id}}) "
        "SET n += $props",
        id=node["id"], props=props
    )

def create_relationship(tx, source_id, rel):
    # Create relationships based on the data (e.g., "Located_In", "RELATED_TO")
    rel_type = rel.get("relation", "RELATED_TO")
    target_id = rel.get("target")
    if not target_id:
        return
    
    # Ensure that both source and target nodes exist before creating the relationship
    cypher = (
        "MATCH (a:Entity {id: $source_id}), (b:Entity {id: $target_id}) "
        f"MERGE (a)-[r:{rel_type}]->(b) "
        "RETURN r"
    )
    tx.run(cypher, source_id=source_id, target_id=target_id)

def main():
    # Load the dataset from the JSON file
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        nodes = json.load(f)

    with driver.session() as session:
        session.execute_write(create_constraints)
        
        # Insert nodes into Neo4j
        for node in tqdm(nodes, desc="Creating nodes"):
            session.execute_write(upsert_node, node)

        # Insert relationships into Neo4j
        for node in tqdm(nodes, desc="Creating relationships"):
            conns = node.get("connections", [])
            for rel in conns:
                session.execute_write(create_relationship, node["id"], rel)

    print("Done loading into Neo4j.")

if __name__ == "__main__":
    main()
