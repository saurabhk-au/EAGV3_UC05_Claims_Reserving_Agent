# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "mcp",
#     "fastmcp",
#     "openpyxl",
#     "prefab-ui",
#     "pydantic",
#     "python-dotenv",
# ]
# ///

import os
import json
import sys
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("ChainLadderServer")

# ────────────────────────────────────────────────────────────────────────────
# Tool 1: Generate Sample Claims Excel
# ────────────────────────────────────────────────────────────────────────────

@mcp.tool()
def generate_sample_claims_excel(file_path: str) -> str:
    """Generates a sample claim development triangle Excel sheet for two lines of business: Motor and Property.
    
    The triangles contain cumulative paid claims by Accident Year and Development Lag.
    """
    wb = openpyxl.Workbook()
    
    # Motor claims (cumulative)
    ws_motor = wb.active
    ws_motor.title = "Motor"
    
    motor_data = [
        ["Accident Year", "Lag 0", "Lag 1", "Lag 2", "Lag 3", "Lag 4"],
        [2021, 5000, 7500, 9000, 10000, 10500],
        [2022, 6000, 9200, 11000, 12000, None],
        [2023, 5500, 8500, 10200, None, None],
        [2024, 6500, 10000, None, None, None],
        [2025, 7000, None, None, None, None]
    ]
    
    for r in motor_data:
        ws_motor.append(r)
        
    # Property claims (cumulative)
    ws_prop = wb.create_sheet(title="Property")
    prop_data = [
        ["Accident Year", "Lag 0", "Lag 1", "Lag 2", "Lag 3", "Lag 4"],
        [2021, 8000, 11000, 12500, 13200, 13500],
        [2022, 9000, 12500, 14200, 15000, None],
        [2023, 8500, 11800, 13400, None, None],
        [2024, 9500, 13200, None, None, None],
        [2025, 10000, None, None, None, None]
    ]
    
    for r in prop_data:
        ws_prop.append(r)
        
    # Auto-fit columns
    for ws in [ws_motor, ws_prop]:
        for col in ws.columns:
            max_len = max(len(str(cell.value or '')) for cell in col)
            ws.column_dimensions[col[0].column_letter].width = max(max_len + 3, 12)
            
    wb.save(file_path)
    return f"Successfully generated sample claims Excel at {os.path.abspath(file_path)}"


# ────────────────────────────────────────────────────────────────────────────
# Tool 2: Read Claims Excel
# ────────────────────────────────────────────────────────────────────────────

@mcp.tool()
def read_claims_excel(file_path: str) -> str:
    """Reads cumulative claim triangles for both Motor and Property sheets from the Excel file."""
    if not os.path.exists(file_path):
        return json.dumps({"error": f"File {file_path} not found."})
        
    wb = openpyxl.load_workbook(file_path, data_only=True)
    sheets = wb.sheetnames
    
    out = {}
    for sname in ["Motor", "Property"]:
        if sname not in sheets:
            continue
        ws = wb[sname]
        triangle = []
        
        # Assume row 1 is header: Accident Year, Lag 0, Lag 1, etc.
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
            
        for row in rows[1:]:
            ay = row[0]
            if ay is None:
                continue
            # Collect cumulative claims values (excluding AY)
            values = []
            for val in row[1:]:
                if val is None or str(val).strip() == "":
                    values.append(None)
                else:
                    try:
                        values.append(float(val))
                    except ValueError:
                        values.append(None)
            
            # Trim trailing Nones to make it a standard triangle
            while values and values[-1] is None:
                values.pop()
                
            triangle.append(values)
            
        # Pad with Nones to max width
        max_width = max(len(row) for row in triangle)
        for row in triangle:
            while len(row) < max_width:
                row.append(None)
                
        out[sname] = triangle
        
    return json.dumps(out)


# (Removed calculate_chain_ladder - we will use the mcp-chainladder package instead)

# ────────────────────────────────────────────────────────────────────────────
# Tool 3: Write Summary Excel
# ────────────────────────────────────────────────────────────────────────────

@mcp.tool()
def write_summary_excel(output_path: str, motor_results_json: str, property_results_json: str, motor_triangle_json: str, property_triangle_json: str) -> str:
    """Writes the Chain Ladder actuarial calculation results to a summary Excel file."""
    try:
        motor_results = json.loads(motor_results_json)
        property_results = json.loads(property_results_json)
        motor_tri = json.loads(motor_triangle_json)
        property_tri = json.loads(property_triangle_json)
    except Exception as e:
        return f"Error parsing results JSON: {e}"
        
    results = {
        "Motor": {"res": motor_results, "tri": motor_tri},
        "Property": {"res": property_results, "tri": property_tri}
    }
        
    wb = openpyxl.Workbook()
    # Remove default sheet
    default_sheet = wb.active
    wb.remove(default_sheet)
    
    # Stylings
    header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    bold_font = Font(name="Calibri", size=11, bold=True)
    center_align = Alignment(horizontal="center", vertical="center")
    right_align = Alignment(horizontal="right", vertical="center")
    
    for lob, lob_res in results.items():
        ws = wb.create_sheet(title=f"{lob} Reserves")
        
        # 1. Main reserves table
        ws.append([])
        ws.append([f"{lob} Reserving Summary (Chain Ladder)"])
        ws.cell(row=2, column=1).font = Font(name="Calibri", size=14, bold=True, color="1F497D")
        ws.append([])
        
        headers = ["Accident Year", "Latest Cumulative Claims", "CDF", "Ultimate Claims", "IBNR (Outstanding)"]
        ws.append(headers)
        
        # Style headers
        h_row = 4
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=h_row, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = center_align
            
        orig_tri = lob_res["tri"]
        ultimates = lob_res["res"]["ultimates"]
        ibnr = lob_res["res"]["ibnr"]
        cdfs = lob_res["res"]["cdf"]
        latest_diagonals = lob_res["res"]["latest_diagonal"]
        
        row_idx = 5
        total_latest = 0.0
        total_ultimate = 0.0
        total_ibnr = 0.0
        
        for i, ay_row in enumerate(orig_tri):
            latest_val = latest_diagonals[i]
            # Match latest CDF
            m = len([x for x in ay_row if x is not None]) - 1
            cdf_val = cdfs[m]
            ult_val = ultimates[i]
            ibnr_val = ibnr[i]
            ay_str = 2021 + i # Assuming start year 2021 for sample
            
            ws.append([ay_str, latest_val, cdf_val, ult_val, ibnr_val])
            
            # Formattings
            ws.cell(row=row_idx, column=1).alignment = center_align
            ws.cell(row=row_idx, column=2).number_format = "$#,##0.00"
            ws.cell(row=row_idx, column=3).number_format = "0.0000"
            ws.cell(row=row_idx, column=4).number_format = "$#,##0.00"
            ws.cell(row=row_idx, column=5).number_format = "$#,##0.00"
            
            total_latest += latest_val
            total_ultimate += ult_val
            total_ibnr += ibnr_val
            row_idx += 1
            
        # Add totals row
        ws.append(["Total", total_latest, "", total_ultimate, total_ibnr])
        for col_idx in range(1, 6):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.font = bold_font
            if col_idx == 1:
                cell.alignment = center_align
            elif col_idx in [2, 4, 5]:
                cell.number_format = "$#,##0.00"
                
        # Remove the triangle visualization for brevity, just totals
        pass
            
    wb.save(output_path)
    return f"Successfully saved reserves summary Excel at {os.path.abspath(output_path)}"


# ────────────────────────────────────────────────────────────────────────────
# Tool 4: Generate Prefab Dashboard Code
# ────────────────────────────────────────────────────────────────────────────

@mcp.tool()
def generate_prefab_dashboard(motor_results_json: str, property_results_json: str, motor_triangle_json: str, property_triangle_json: str, logs_json: str, output_path: str) -> str:
    """Generates a Prefab Dashboard Python script representing the actuarial results and LLM logs."""
    try:
        motor_res = json.loads(motor_results_json)
        prop_res = json.loads(property_results_json)
        motor_tri = json.loads(motor_triangle_json)
        prop_tri = json.loads(property_triangle_json)
    except Exception as e:
        return f"Error parsing results JSON: {e}"

    try:
        logs = json.loads(logs_json)
    except Exception:
        logs = []

    # Calculate global metrics
    total_ibnr_motor = motor_res.get("total_ibnr", 0)
    total_ibnr_prop = prop_res.get("total_ibnr", 0)
    total_ibnr = total_ibnr_motor + total_ibnr_prop
    
    ay_list = [f"{2021+i}" for i in range(len(motor_res.get("ultimates", [])))]
    
    # Prepare chart series data
    motor_ibnr_series = motor_res.get("ibnr", [])
    prop_ibnr_series = prop_res.get("ibnr", [])
    
    motor_vol = motor_res.get("volume_factors") or motor_res.get("selected_factors") or []
    prop_vol = prop_res.get("volume_factors") or prop_res.get("selected_factors") or []
    
    # Build chart data rows — one dict per accident year with motor + property IBNR
    chart_rows = [
        {"ay": ay_list[i], "motor": round(motor_ibnr_series[i], 2), "property": round(prop_ibnr_series[i], 2)}
        for i in range(len(ay_list))
    ]
    
    # Format tables as rows for Prefab Tab
    motor_rows = []
    for i, ay in enumerate(ay_list):
        latest = motor_res["latest_diagonal"][i]
        m = len([x for x in motor_tri[i] if x is not None]) - 1
        cdf = motor_res["cdf"][m]
        ult = motor_res["ultimates"][i]
        ib = motor_res["ibnr"][i]
        motor_rows.append([ay, f"${latest:,.2f}", f"{cdf:.4f}", f"${ult:,.2f}", f"${ib:,.2f}"])
        
    prop_rows = []
    for i, ay in enumerate(ay_list):
        latest = prop_res["latest_diagonal"][i]
        m = len([x for x in prop_tri[i] if x is not None]) - 1
        cdf = prop_res["cdf"][m]
        ult = prop_res["ultimates"][i]
        ib = prop_res["ibnr"][i]
        prop_rows.append([ay, f"${latest:,.2f}", f"{cdf:.4f}", f"${ult:,.2f}", f"${ib:,.2f}"])
        
    log_rows = [[log] for log in logs]
    
    # Build Prefab script code
    app_code = f"""# Generated Prefab Dashboard
from prefab_ui.app import PrefabApp
from prefab_ui.components import (
    Badge, Card, CardContent, CardHeader, CardTitle, Column, H1, H2, H3, Muted, Row, Tab, Tabs, Text, Table
)
from prefab_ui.components.charts import BarChart, ChartSeries
CustomCSS = ""

with PrefabApp(css_class="max-w-5xl mx-auto p-6") as app:
    with Card():
        with CardHeader():
            CardTitle('Actuarial Reserving Dashboard (Chain Ladder)')
        with CardContent():
            with Tabs(value='summary'):
                with Tab('Summary', value='summary'):
                    with Column(gap=6):
                        # Global statistics
                        with Row(gap=4):
                            with Card(css_class="flex-1 p-4"):
                                Muted("Total Portfolio IBNR")
                                H1("${total_ibnr:,.2f}")
                            with Card(css_class="flex-1 p-4"):
                                Muted("Motor IBNR")
                                H2("${total_ibnr_motor:,.2f}")
                            with Card(css_class="flex-1 p-4"):
                                Muted("Property IBNR")
                                H2("${total_ibnr_prop:,.2f}")
                        
                        # Comparison Chart
                        H3("Outstanding Claims (IBNR) by Accident Year")
                        BarChart(
                            data={chart_rows},
                            x_axis="ay",
                            series=[
                                ChartSeries(data_key="motor", label="Motor"),
                                ChartSeries(data_key="property", label="Property")
                             ]
                        )
                
                with Tab('Motor LOB', value='motor'):
                    with Column(gap=4):
                        H3("Motor Reserving Calculations")
                        Table(
                            headers=["Accident Year", "Latest Cumulative", "Latest CDF", "Ultimate Claims", "IBNR"],
                            rows={motor_rows}
                        )
                        
                        H3("Development Factors (Age-to-Age)")
                        with Row(gap=2):
                            for idx, f in enumerate({motor_vol}):
                                with Card(css_class="p-3"):
                                    Muted(f"Lag {{idx}} -> {{idx+1}}")
                                    Text(f"{{f:.4f}}")
                                    
                with Tab('Property LOB', value='property'):
                    with Column(gap=4):
                        H3("Property Reserving Calculations")
                        Table(
                            headers=["Accident Year", "Latest Cumulative", "Latest CDF", "Ultimate Claims", "IBNR"],
                            rows={prop_rows}
                        )
                        
                        H3("Development Factors (Age-to-Age)")
                        with Row(gap=2):
                            for idx, f in enumerate({prop_vol}):
                                with Card(css_class="p-3"):
                                    Muted(f"Lag {{idx}} -> {{idx+1}}")
                                    Text(f"{{f:.4f}}")
                                    
                with Tab('LLM Trace Logs', value='logs'):
                    with Column(gap=4):
                        H3("Agent AgentTrace Logs")
                        Table(
                            headers=["Event Description"],
                            rows={log_rows}
                        )
"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(app_code)

    return f"Prefab Dashboard generated at {os.path.abspath(output_path)}. Run 'prefab serve {os.path.basename(output_path)}' to view it."



if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "dev":
        mcp.run()
    else:
        mcp.run(transport="stdio")
