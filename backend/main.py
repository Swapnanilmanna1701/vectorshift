from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any
from collections import defaultdict

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class PipelineData(BaseModel):
    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]

def is_dag(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> bool:
    """
    Check if the graph formed by nodes and edges is a valid Directed Acyclic Graph (DAG).
    
    A valid pipeline DAG must:
    1. Have at least one input node (customInput)
    2. Have at least one output node (customOutput)
    3. Have all nodes connected (no isolated nodes)
    4. Form a directed path from inputs to outputs
    5. Have no cycles
    6. Be non-empty (have at least one node)
    """
    
    # Empty pipeline is not a valid DAG
    if not nodes or len(nodes) == 0:
        return False
    
    # Build node type mapping
    node_types = {node['id']: node.get('type', '') for node in nodes}
    all_node_ids = set(node['id'] for node in nodes)
    
    # 1. Check for required node types
    has_input = any(node.get('type') == 'customInput' for node in nodes)
    has_output = any(node.get('type') == 'customOutput' for node in nodes)
    
    if not has_input or not has_output:
        return False
    
    # Build adjacency maps (forward and reverse)
    forward_graph = defaultdict(list)  # node -> list of outgoing neighbors
    reverse_graph = defaultdict(list)  # node -> list of incoming neighbors
    
    for edge in edges:
        source = edge.get('source')
        target = edge.get('target')
        if source and target:
            forward_graph[source].append(target)
            reverse_graph[target].append(source)
    
    # 2. Find all input and output nodes
    input_nodes = [node['id'] for node in nodes if node.get('type') == 'customInput']
    output_nodes = [node['id'] for node in nodes if node.get('type') == 'customOutput']
    
    # 3. Check connectivity: All nodes must be reachable from at least one input
    def bfs_reachable(start_nodes, graph):
        """BFS to find all reachable nodes from start_nodes"""
        visited = set()
        queue = list(start_nodes)
        visited.update(start_nodes)
        
        while queue:
            node = queue.pop(0)
            for neighbor in graph.get(node, []):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        
        return visited
    
    # Check forward reachability from inputs
    reachable_from_inputs = bfs_reachable(input_nodes, forward_graph)
    
    # Check backward reachability from outputs
    reachable_to_outputs = bfs_reachable(output_nodes, reverse_graph)
    
    # All nodes must be reachable from inputs AND able to reach outputs
    if reachable_from_inputs != all_node_ids or reachable_to_outputs != all_node_ids:
        return False
    
    # 4. Check that non-input nodes have incoming edges and non-output nodes have outgoing edges
    for node_id in all_node_ids:
        node_type = node_types.get(node_id, '')
        
        # Non-input nodes must have at least one incoming edge
        if node_type != 'customInput' and not reverse_graph.get(node_id):
            return False
        
        # Non-output nodes must have at least one outgoing edge
        if node_type != 'customOutput' and not forward_graph.get(node_id):
            return False
    
    # 5. Check for cycles using DFS with white-gray-black coloring
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {node: WHITE for node in all_node_ids}
    
    def has_cycle(node):
        """Returns True if a cycle is detected"""
        if color[node] == GRAY:
            return True  # Back edge found - cycle detected
        if color[node] == BLACK:
            return False  # Already processed
            
        color[node] = GRAY
        
        for neighbor in forward_graph.get(node, []):
            if has_cycle(neighbor):
                return True
        
        color[node] = BLACK
        return False
    
    # Check for cycles starting from all nodes
    for node in all_node_ids:
        if color[node] == WHITE:
            if has_cycle(node):
                return False
    
    return True

@app.get('/')
def read_root():
    return {'Ping': 'Pong'}

@app.post('/pipelines/parse')
def parse_pipeline(pipeline: PipelineData):
    num_nodes = len(pipeline.nodes)
    num_edges = len(pipeline.edges)
    dag_status = is_dag(pipeline.nodes, pipeline.edges)
    
    return {
        'num_nodes': num_nodes,
        'num_edges': num_edges,
        'is_dag': dag_status
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
