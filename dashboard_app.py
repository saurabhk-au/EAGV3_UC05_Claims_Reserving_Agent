# Generated Prefab Dashboard
from prefab_ui.app import PrefabApp
from prefab_ui.components import (
    Badge, Card, CardContent, CardHeader, CardTitle, Column, H1, H2, H3, Muted, Row, Tab, Tabs, Text, Table
)
from prefab_ui.components.charts import BarChart, ChartSeries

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
                            for idx, f in enumerate([1.5304347826087, 1.1984126984127, 1.1, 1.05]):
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
                            for idx, f in enumerate([1.38571428571429, 1.13597733711048, 1.0561797752809, 1.02272727272727]):
                                with Card(css_class="p-3"):
                                    Muted(f"Lag {idx} -> {idx+1}")
                                    Text(f"{f:.4f}")
                                    
                with Tab('LLM Trace Logs', value='logs'):
                    with Column(gap=4):
                        H3("Agent AgentTrace Logs")
                        Table(
                            headers=["Event Description"],
                            rows=[]
                        )
