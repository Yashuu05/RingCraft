from langgraph.graph import END, START, StateGraph

from backend.workflow.agents import RingflowAgents
from backend.workflow.nodes import build_workflow_nodes
from backend.workflow.states import WorkflowState


def build_workflow_graph(
    agents_factory: RingflowAgents | None = None,
    checkpointer=None,
):
    """Build and compile the RingCraft v1 LangGraph workflow."""
    nodes = build_workflow_nodes(agents_factory=agents_factory)

    builder = StateGraph(WorkflowState)
    builder.add_node("scanner", nodes["scanner"])
    builder.add_node("planner", nodes["planner"])
    builder.add_node("executor", nodes["executor"])
    builder.add_node("report", nodes["report"])

    builder.add_conditional_edges(
        START,
        nodes["if_allowed_dir_exists"],
        {
            True: "scanner",
            False: END,
        },
    )
    builder.add_edge("scanner", "planner")
    builder.add_edge("planner", "executor")
    builder.add_edge("executor", "report")
    builder.add_edge("report", END)

    return builder.compile(checkpointer=checkpointer)


graph = build_workflow_graph()
