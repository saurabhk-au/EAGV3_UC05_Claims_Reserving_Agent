# Generated Prefab Dashboard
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
                                H1("$25,267.53")
                            with Card(css_class="flex-1 p-4"):
                                Muted("Motor IBNR")
                                H2("$13,851.30")
                            with Card(css_class="flex-1 p-4"):
                                Muted("Property IBNR")
                                H2("$11,416.23")
                        
                        # Comparison Chart
                        H3("Outstanding Claims (IBNR) by Accident Year")
                        BarChart(
                            data=[{'ay': '2021', 'motor': 0, 'property': 0}, {'ay': '2022', 'motor': 600, 'property': 340.91}, {'ay': '2023', 'motor': 1581, 'property': 1074.46}, {'ay': '2024', 'motor': 3841.67, 'property': 2997.25}, {'ay': '2025', 'motor': 7828.64, 'property': 7003.61}],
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
                            rows=[['2021', '$10,500.00', '1.0000', '$10,500.00', '$0.00'], ['2022', '$12,000.00', '1.0500', '$12,600.00', '$600.00'], ['2023', '$10,200.00', '1.1550', '$11,781.00', '$1,581.00'], ['2024', '$10,000.00', '1.3842', '$13,841.67', '$3,841.67'], ['2025', '$7,000.00', '2.1184', '$14,828.64', '$7,828.64']]
                        )
                        
                        H3("Development Factors (Age-to-Age)")
                        with Row(gap=2):
                            for idx, f in enumerate([]):
                                with Card(css_class="p-3"):
                                    Muted(f"Lag {idx} -> {idx+1}")
                                    Text(f"{f:.4f}")
                                    
                with Tab('Property LOB', value='property'):
                    with Column(gap=4):
                        H3("Property Reserving Calculations")
                        Table(
                            headers=["Accident Year", "Latest Cumulative", "Latest CDF", "Ultimate Claims", "IBNR"],
                            rows=[['2021', '$13,500.00', '1.0000', '$13,500.00', '$0.00'], ['2022', '$15,000.00', '1.0227', '$15,340.91', '$340.91'], ['2023', '$13,400.00', '1.0802', '$14,474.46', '$1,074.46'], ['2024', '$13,200.00', '1.2271', '$16,197.25', '$2,997.25'], ['2025', '$10,000.00', '1.7004', '$17,003.61', '$7,003.61']]
                        )
                        
                        H3("Development Factors (Age-to-Age)")
                        with Row(gap=2):
                            for idx, f in enumerate([]):
                                with Card(css_class="p-3"):
                                    Muted(f"Lag {idx} -> {idx+1}")
                                    Text(f"{f:.4f}")
                                    
                with Tab('LLM Trace Logs', value='logs'):
                    with Column(gap=4):
                        H3("Agent AgentTrace Logs")
                        Table(
                            headers=["Event Description"],
                            rows=[["Goal: Generate sample cumulative claims triangles for Motor and Property LOBs. Calculate the reserving factors, completed triangles, ultimate claims and IBNR. Write these results to 'claims_summary.xlsx' and generate a dashboard using the generate_prefab_dashboard tool saved to 'dashboard_app.py'."], ['Turn 1 LLM: Tool calls generated'], ['Tool Call: generate_sample_claims_excel -> Successfully generated sample claims Excel at C:\\Users\\bhamb\\Downloads\\EAG V3\\UC05\\claims_data.xlsx'], ['Turn 2 LLM: {\n  "step": "step_1_generate_data",\n  "reasoning_type": "tool_call",\n  "reasoning": "I have generated the sample claims data in \'claims_data.xlsx\' as requested.",\n  "action": "generate_sample_claims_excel",\n  "input": "file_path=\'claims_data.xlsx\'",\n  "output": "Successfully generated sample claims Excel at C:\\\\Users\\\\bhamb\\\\Downloads\\\\EAG V3\\\\UC05\\\\claims_data.xlsx",\n  "status": "complete"\n}'], ['Turn 3 LLM: Tool calls generated'], ['Tool Call: read_claims_excel -> {"Motor": [[5000.0, 7500.0, 9000.0, 10000.0, 10500.0], [6000.0, 9200.0, 11000.0, 12000.0, null], [5500.0, 8500.0, 10200.0, null, null], [6500.0, 10000'], ['Turn 4 LLM: {\n  "step": "step_2_read_data",\n  "reasoning_type": "tool_call",\n  "reasoning": "I have read the claims data from the Excel file and retrieved the Motor and Property triangles.",\n  "action": "read_claims_excel",\n  "input": "file_path=\'claims_data.xlsx\'",\n  "output": "Motor: [[5000,7500,9000,10000,10500],[6000,9200,11000,12000,null],[5500,8500,10200,null,null],[6500,10000,null,null,null],[7000,null,null,null,null]], Property: [[8000,11000,12500,13200,13500],[9000,12500,14200,15000,null],[8500,11800,13400,null,null],[9500,13200,null,null,null],[10000,null,null,null,null]]",\n  "status": "complete"\n}{\n  "step": "step_3_validate_data",\n  "reasoning_type": "validation",\n  "reasoning": "Checking that both triangles are non-empty and have the correct structure (5x5). Both triangles are 5x5 and contain numeric data, so validation is successful.",\n  "action": "none",\n  "input": "Motor and Property triangles",\n  "output": "Validation successful.",\n  "status": "complete"\n}'], ['Tool Call: compute_chain_ladder -> {\n  "volume_factors": [\n    1.5304347826086957,\n    1.1984126984126984,\n    1.1,\n    1.05\n  ],\n  "simple_factors": [\n    1.5293123543123541,\n    1.198'], ['Turn 5 LLM: Tool calls generated'], ['Tool Call: compute_chain_ladder -> {\n  "volume_factors": [\n    1.3857142857142857,\n    1.1359773371104815,\n    1.0561797752808988,\n    1.0227272727272727\n  ],\n  "simple_factors": [\n    '], ['Turn 6 LLM: {\n  "step": "step_4_5_compute_chain_ladder",\n  "reasoning_type": "arithmetic",\n  "reasoning": "Computed Chain Ladder for both Motor and Property lines. Results are stored in the tool outputs.",\n  "action": "compute_chain_ladder",\n  "input": "Motor and Property triangles",\n  "output": "Motor IBNR: 13851.3, Property IBNR: 11416.2",\n  "status": "complete"\n}{\n  "step": "step_6_verify_results",\n  "reasoning_type": "verification",\n  "reasoning": "Checking results: IBNR values are positive, totals are consistent with the input triangles. The results appear reasonable.",\n  "action": "none",\n  "input": "Motor and Property results",\n  "output": "Verification successful.",\n  "status": "complete"\n}'], ["Tool Call: write_summary_excel -> Error executing tool write_summary_excel: 'latest_diagonal'"], ['Turn 7 LLM: Tool calls generated'], ['Tool Call: write_summary_excel -> Successfully saved reserves summary Excel at C:\\Users\\bhamb\\Downloads\\EAG V3\\UC05\\claims_summary.xlsx'], ['Turn 8 LLM: Tool calls generated']]
                        )
