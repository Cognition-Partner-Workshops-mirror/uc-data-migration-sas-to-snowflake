"""
Hierarchical Account Viewer - Streamlit Application

A Streamlit app that displays hierarchical accounting data in an interactive
tree view with expand/collapse functionality and balance rollup calculations.
Supports both sample data and CSV file uploads.
"""

import streamlit as st
import pandas as pd


# --- 1. Sample Data ---
# Default dataset representing a chart of accounts with parent-child relationships
SAMPLE_DATA = [
    {"Account": "Assets", "Parent_Account": None, "Balance": 0},
    {"Account": "Current Assets", "Parent_Account": "Assets", "Balance": 0},
    {"Account": "Cash", "Parent_Account": "Current Assets", "Balance": 50000},
    {"Account": "Receivables", "Parent_Account": "Current Assets", "Balance": 30000},
    {"Account": "Fixed Assets", "Parent_Account": "Assets", "Balance": 0},
    {"Account": "Equipment", "Parent_Account": "Fixed Assets", "Balance": 120000},
    {"Account": "Buildings", "Parent_Account": "Fixed Assets", "Balance": 500000},
    {"Account": "Liabilities", "Parent_Account": None, "Balance": 0},
    {"Account": "Current Liab", "Parent_Account": "Liabilities", "Balance": 0},
    {"Account": "Payables", "Parent_Account": "Current Liab", "Balance": 25000},
    {"Account": "Short-term Debt", "Parent_Account": "Current Liab", "Balance": 40000},
    {"Account": "Long-term Debt", "Parent_Account": "Liabilities", "Balance": 200000},
]


def build_children_map(df):
    """
    Build a dictionary mapping each account to its list of child accounts.

    Args:
        df: DataFrame with 'Account' and 'Parent_Account' columns.

    Returns:
        dict mapping parent account names to lists of child account names.
    """
    children_map = {}
    for _, row in df.iterrows():
        parent = row["Parent_Account"]
        account = row["Account"]
        if parent is not None and parent != "":
            if parent not in children_map:
                children_map[parent] = []
            children_map[parent].append(account)
    return children_map


def get_subtree_balance(account, children_map, df):
    """
    Recursively compute the rollup balance for an account.

    For leaf nodes, returns the account's own Balance value.
    For parent nodes, returns the sum of all descendant Balance values.

    Args:
        account: The account name to compute the balance for.
        children_map: Dict mapping parent accounts to their children.
        df: DataFrame containing account data.

    Returns:
        float: The aggregated balance for the account subtree.
    """
    children = children_map.get(account, [])
    if not children:
        # Leaf node — return its own balance
        row = df[df["Account"] == account]
        if not row.empty:
            return row.iloc[0]["Balance"]
        return 0
    # Parent node — sum all descendants recursively
    total = 0
    for child in children:
        total += get_subtree_balance(child, children_map, df)
    return total


def get_root_accounts(df):
    """
    Identify root-level accounts (those with no parent).

    Root nodes are rows where Parent_Account is None or empty string.

    Args:
        df: DataFrame with 'Parent_Account' column.

    Returns:
        list of root account names.
    """
    roots = []
    for _, row in df.iterrows():
        if row["Parent_Account"] is None or row["Parent_Account"] == "":
            roots.append(row["Account"])
    return roots


def render_row(account, depth, children_map, df):
    """
    Recursively render a single account row with expand/collapse toggle.

    Uses st.session_state.expanded to track which accounts are expanded.
    Displays indented account name with toggle button and formatted balance.
    Recursively renders children when the account is expanded.

    Args:
        account: The account name to render.
        depth: Current nesting depth (for indentation).
        children_map: Dict mapping parent accounts to their children.
        df: DataFrame containing account data.
    """
    children = children_map.get(account, [])
    has_children = len(children) > 0

    # Determine if this account is currently expanded
    is_expanded = account in st.session_state.expanded

    # Compute balance (aggregated for parents, direct for leaves)
    balance = get_subtree_balance(account, children_map, df)

    # Build toggle indicator — ➕/➖ icons for expandable nodes, no icon for leaves
    if has_children:
        toggle = "➖" if is_expanded else "➕"
    else:
        toggle = ""  # Leaf rows show no icon

    # Render the row using columns layout
    cols = st.columns([3, 2])

    with cols[0]:
        # Indented account name with toggle using inline HTML/CSS
        indent_px = depth * 30
        if has_children:
            # Render clickable toggle icon (➕/➖) with HTML for parent accounts
            icon = "&#x2796;" if is_expanded else "&#x2795;"
            st.markdown(
                f'<span style="padding-left:{indent_px}px; cursor:pointer;">'
                f"{icon} <strong>{account}</strong></span>",
                unsafe_allow_html=True,
            )
            # Toggle button to expand/collapse children using ➕/➖ label
            if st.button(
                f"{toggle} {account}",
                key=f"toggle_{account}",
            ):
                if is_expanded:
                    st.session_state.expanded.discard(account)
                else:
                    st.session_state.expanded.add(account)
                st.rerun()
        else:
            # Leaf node — no icon, just indented text
            st.markdown(
                f'<span style="padding-left:{indent_px}px">'
                f"{account}</span>",
                unsafe_allow_html=True,
            )

    with cols[1]:
        # Display formatted balance with commas and dollar sign
        st.markdown(f"${balance:,.2f}")

    # Add a light divider between rows
    st.divider()

    # Recursively render children if expanded
    if is_expanded and has_children:
        for child in children:
            render_row(child, depth + 1, children_map, df)


def load_uploaded_csv(uploaded_file):
    """
    Parse an uploaded CSV file into a DataFrame.

    Expects columns: Account, Parent_Account, Balance.
    Converts empty Parent_Account values to None for root node identification.

    Args:
        uploaded_file: Streamlit UploadedFile object.

    Returns:
        DataFrame with Account, Parent_Account, Balance columns.
    """
    df = pd.read_csv(uploaded_file)
    # Ensure expected columns exist
    required_cols = {"Account", "Parent_Account", "Balance"}
    if not required_cols.issubset(set(df.columns)):
        st.error(
            f"CSV must contain columns: {required_cols}. "
            f"Found: {set(df.columns)}"
        )
        return None
    # Convert NaN/empty Parent_Account to None for root node detection
    df["Parent_Account"] = df["Parent_Account"].apply(
        lambda x: None if pd.isna(x) or str(x).strip() == "" else str(x).strip()
    )
    df["Account"] = df["Account"].astype(str).str.strip()
    df["Balance"] = pd.to_numeric(df["Balance"], errors="coerce").fillna(0)
    return df


def main():
    """
    Main application entrypoint.

    Sets up the page config, handles CSV upload, builds the tree structure,
    and renders the hierarchical account viewer.
    """
    # Page configuration
    st.set_page_config(page_title="Hierarchical Account Viewer", layout="wide")
    st.title("Hierarchical Account Viewer")

    # Initialize session state for expand/collapse tracking
    if "expanded" not in st.session_state:
        st.session_state.expanded = set()

    # --- 7. Optional CSV Upload ---
    st.markdown("### Upload Custom Data (Optional)")
    uploaded_file = st.file_uploader(
        "Upload a CSV with columns: Account, Parent_Account, Balance",
        type=["csv"],
        key="csv_uploader",
    )

    # Determine data source: uploaded CSV or sample data
    if uploaded_file is not None:
        df = load_uploaded_csv(uploaded_file)
        if df is None:
            # Fallback to sample data on parse error
            st.warning("Using sample data due to CSV parsing error.")
            df = pd.DataFrame(SAMPLE_DATA)
        else:
            st.success(f"Loaded {len(df)} accounts from uploaded CSV.")
    else:
        df = pd.DataFrame(SAMPLE_DATA)

    st.markdown("---")

    # --- 2. Build tree structure ---
    children_map = build_children_map(df)
    root_accounts = get_root_accounts(df)

    # --- 4. Main App Layout ---
    # Header row
    cols = st.columns([3, 2])
    cols[0].markdown("**Account**")
    cols[1].markdown("**Balance**")
    st.divider()

    # Render root-level accounts (triggers recursive rendering)
    for root in root_accounts:
        render_row(root, depth=0, children_map=children_map, df=df)


if __name__ == "__main__":
    main()
