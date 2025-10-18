"""
Impact Co. - Dynamic Cashflow Forecasting Model
Streamlit Web Application

DEPLOYMENT INSTRUCTIONS:
1. Create a new GitHub repository
2. Upload this file as: app.py
3. Create requirements.txt with:
   streamlit
   pandas
   numpy
   plotly
   openpyxl
   xlsxwriter
4. Go to share.streamlit.io
5. Connect your GitHub repo
6. Deploy!

Your app will be live at: https://yourapp.streamlit.app
"""

import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import plotly.graph_objects as go
import plotly.express as px
from io import BytesIO
import warnings
warnings.filterwarnings('ignore')

# Page config
st.set_page_config(
    page_title="Impact Co. Cashflow Forecasting",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
    <style>
    .main {
        background-color: #f8f9fa;
    }
    .stMetric {
        background-color: white;
        padding: 15px;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    h1 {
        color: #1e40af;
    }
    </style>
    """, unsafe_allow_html=True)

# ============================================================================
# DATA GENERATION FUNCTIONS
# ============================================================================

@st.cache_data
def generate_sample_gl_data():
    """Generate sample General Ledger transactions"""
    np.random.seed(42)
    
    dates = pd.date_range(start='2024-07-01', end='2025-06-30', freq='D')
    accounts = {
        'Revenue - Consulting': {'type': 'Revenue', 'range': (5000, 15000)},
        'Revenue - Training': {'type': 'Revenue', 'range': (2000, 8000)},
        'Salaries - Consultants': {'type': 'Staff Costs', 'range': (-8000, -12000)},
        'Salaries - Admin': {'type': 'Staff Costs', 'range': (-3000, -5000)},
        'Office Rent': {'type': 'Overheads', 'range': (-4000, -4000)},
        'Software Subscriptions': {'type': 'Overheads', 'range': (-500, -1500)},
        'Marketing': {'type': 'Overheads', 'range': (-1000, -3000)},
        'Tax Payment': {'type': 'Tax', 'range': (-2000, -5000)},
        'Equipment Purchase': {'type': 'CapEx', 'range': (-5000, -10000)}
    }
    
    transactions = []
    for date in dates:
        for account, details in accounts.items():
            if details['type'] == 'Revenue' and np.random.random() > 0.7:
                amount = np.random.uniform(*details['range'])
                transactions.append({
                    'Date': date,
                    'Account': account,
                    'Category': details['type'],
                    'Amount': amount,
                    'Description': f'{account} transaction'
                })
            elif details['type'] == 'Staff Costs' and date.day in [15, 30]:
                amount = np.random.uniform(*details['range'])
                transactions.append({
                    'Date': date,
                    'Account': account,
                    'Category': details['type'],
                    'Amount': amount,
                    'Description': f'{account} payment'
                })
            elif details['type'] == 'Overheads' and date.day == 1:
                amount = np.random.uniform(*details['range'])
                transactions.append({
                    'Date': date,
                    'Account': account,
                    'Category': details['type'],
                    'Amount': amount,
                    'Description': f'{account} payment'
                })
            elif details['type'] == 'Tax' and date.month % 3 == 0 and date.day == 28:
                amount = np.random.uniform(*details['range'])
                transactions.append({
                    'Date': date,
                    'Account': account,
                    'Category': details['type'],
                    'Amount': amount,
                    'Description': f'{account} payment'
                })
            elif details['type'] == 'CapEx' and date.month % 6 == 0 and date.day == 15:
                amount = np.random.uniform(*details['range'])
                transactions.append({
                    'Date': date,
                    'Account': account,
                    'Category': details['type'],
                    'Amount': amount,
                    'Description': f'{account}'
                })
    
    return pd.DataFrame(transactions)

def generate_budget_data():
    """Generate FY26 budget"""
    months = pd.date_range(start='2025-07-01', end='2026-06-30', freq='MS')
    
    budget = []
    for month in months:
        budget.append({
            'Month': month,
            'Revenue - Consulting': 85000,
            'Revenue - Training': 25000,
            'Salaries - Consultants': -50000,
            'Salaries - Admin': -15000,
            'Office Rent': -4000,
            'Software Subscriptions': -1200,
            'Marketing': -2500,
            'Tax Payment': -8000,
            'Equipment Purchase': -8000 if month.month in [7, 1] else 0
        })
    
    return pd.DataFrame(budget)

# ============================================================================
# DATA PROCESSING FUNCTIONS
# ============================================================================

def process_actuals(gl_data):
    """Process GL data into monthly cashflow"""
    gl_data['Month'] = pd.to_datetime(gl_data['Date']).dt.to_period('M')
    
    monthly = gl_data.groupby(['Month', 'Category'])['Amount'].sum().reset_index()
    monthly_pivot = monthly.pivot(index='Month', columns='Category', values='Amount').fillna(0)
    
    monthly_pivot['Month'] = monthly_pivot.index.to_timestamp()
    monthly_pivot = monthly_pivot.reset_index(drop=True)
    
    return monthly_pivot

def process_budget(budget_data):
    """Process budget into monthly cashflow format"""
    budget_data['Month'] = pd.to_datetime(budget_data['Month'])
    
    categories = {
        'Revenue': ['Revenue - Consulting', 'Revenue - Training'],
        'Staff Costs': ['Salaries - Consultants', 'Salaries - Admin'],
        'Overheads': ['Office Rent', 'Software Subscriptions', 'Marketing'],
        'Tax': ['Tax Payment'],
        'CapEx': ['Equipment Purchase']
    }
    
    result = budget_data[['Month']].copy()
    for category, accounts in categories.items():
        result[category] = budget_data[accounts].sum(axis=1)
    
    return result

def create_forecast(actuals, budget, assumptions):
    """Create rolling forecast combining actuals and budget"""
    actuals['Type'] = 'Actual'
    budget['Type'] = 'Forecast'
    
    forecast = pd.concat([actuals, budget], ignore_index=True)
    forecast = forecast.sort_values('Month').reset_index(drop=True)
    
    forecast_start = actuals['Month'].max() + pd.DateOffset(months=1)
    forecast_mask = forecast['Month'] >= forecast_start
    
    for category in ['Revenue', 'Staff Costs', 'Overheads']:
        if category in forecast.columns and category in assumptions:
            growth = assumptions[category]
            forecast.loc[forecast_mask, category] = forecast.loc[forecast_mask, category] * (1 + growth)
    
    return forecast

def calculate_cashflow(data, opening_balance):
    """Calculate cashflow metrics"""
    df = data.copy()
    
    for col in ['Revenue', 'Staff Costs', 'Overheads', 'Tax', 'CapEx']:
        if col not in df.columns:
            df[col] = 0
    
    df['Inflows'] = df['Revenue']
    df['Outflows'] = abs(df['Staff Costs']) + abs(df['Overheads']) + abs(df['Tax']) + abs(df['CapEx'])
    df['Net Cashflow'] = df['Inflows'] - df['Outflows']
    
    df['Opening Balance'] = 0
    df['Closing Balance'] = 0
    
    balance = opening_balance
    for i in range(len(df)):
        df.loc[i, 'Opening Balance'] = balance
        df.loc[i, 'Closing Balance'] = balance + df.loc[i, 'Net Cashflow']
        balance = df.loc[i, 'Closing Balance']
    
    return df

def calculate_kpis(cashflow_data):
    """Calculate key performance indicators"""
    actuals = cashflow_data[cashflow_data['Type'] == 'Actual']
    
    current_cash = actuals['Closing Balance'].iloc[-1]
    
    recent_6 = actuals.tail(6)
    avg_monthly_burn = recent_6['Outflows'].mean()
    cash_runway = current_cash / avg_monthly_burn if avg_monthly_burn > 0 else 0
    
    revenue_growth = ((actuals['Revenue'].iloc[-1] / actuals['Revenue'].iloc[0]) - 1) * 100
    expense_ratio = (abs(actuals['Staff Costs'].iloc[-1]) / actuals['Revenue'].iloc[-1]) * 100
    
    return {
        'current_cash': current_cash,
        'cash_runway': cash_runway,
        'revenue_growth': revenue_growth,
        'expense_ratio': expense_ratio,
        'avg_burn': avg_monthly_burn
    }

# ============================================================================
# EXCEL EXPORT FUNCTION
# ============================================================================

def create_excel_download(cashflow_data, gl_data, budget_data, kpis):
    """Create Excel file for download"""
    output = BytesIO()
    
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        workbook = writer.book
        
        # Formats
        header_format = workbook.add_format({
            'bold': True,
            'bg_color': '#4F46E5',
            'font_color': 'white',
            'border': 1
        })
        money_format = workbook.add_format({'num_format': '$#,##0'})
        percent_format = workbook.add_format({'num_format': '0.0%'})
        
        # Dashboard
        dashboard_data = {
            'Metric': ['Current Cash Balance', 'Cash Runway (Months)', 
                      'Revenue Growth (YoY)', 'Expense Ratio', 'Avg Monthly Burn'],
            'Value': [
                kpis['current_cash'],
                kpis['cash_runway'],
                kpis['revenue_growth'] / 100,
                kpis['expense_ratio'] / 100,
                kpis['avg_burn']
            ]
        }
        dashboard_df = pd.DataFrame(dashboard_data)
        dashboard_df.to_excel(writer, sheet_name='Dashboard', index=False)
        
        worksheet = writer.sheets['Dashboard']
        worksheet.set_column('B:B', 20, money_format)
        
        # Cashflow Forecast
        cashflow_export = cashflow_data[[
            'Month', 'Type', 'Opening Balance', 'Inflows', 'Outflows', 
            'Net Cashflow', 'Closing Balance'
        ]].copy()
        cashflow_export['Month'] = cashflow_export['Month'].dt.strftime('%b %Y')
        cashflow_export.to_excel(writer, sheet_name='Cashflow Forecast', index=False)
        
        worksheet = writer.sheets['Cashflow Forecast']
        worksheet.set_column('C:G', 15, money_format)
        
        # GL Actuals
        gl_export = gl_data.copy()
        gl_export['Date'] = pd.to_datetime(gl_export['Date']).dt.strftime('%Y-%m-%d')
        gl_export.to_excel(writer, sheet_name='GL_Actuals', index=False)
        
        # Budget
        budget_export = budget_data.copy()
        budget_export['Month'] = pd.to_datetime(budget_export['Month']).dt.strftime('%b %Y')
        budget_export.to_excel(writer, sheet_name='FY26_Budget', index=False)
        
        # Instructions
        instructions = pd.DataFrame({
            'Step': ['1', '2', '3', '4', '5'],
            'Task': [
                'Export GL Data',
                'Update GL_Actuals',
                'Review COA Mapping',
                'Update Assumptions',
                'Refresh Dashboard'
            ],
            'Details': [
                'Export from QuickBooks: Reports → Transaction Detail',
                'Paste new transactions into GL_Actuals tab',
                'Assign categories to any new accounts',
                'Adjust growth rates and assumptions as needed',
                'Press F9 or use Data → Refresh All'
            ]
        })
        instructions.to_excel(writer, sheet_name='Instructions', index=False)
        worksheet = writer.sheets['Instructions']
        worksheet.set_column('A:A', 8)
        worksheet.set_column('B:B', 25)
        worksheet.set_column('C:C', 50)
    
    output.seek(0)
    return output

# ============================================================================
# STREAMLIT APP
# ============================================================================

def main():
    # Title and intro
    st.title("💰 Impact Co. Cashflow Forecasting Model")
    st.markdown("**Dynamic 18-Month Rolling Forecast | Professional Demo Version**")
    st.markdown("---")
    
    # Sidebar - Assumptions
    st.sidebar.header("🎯 Forecast Assumptions")
    
    opening_balance = st.sidebar.number_input(
        "Opening Cash Balance ($)",
        min_value=0,
        value=125000,
        step=5000,
        help="Starting cash position"
    )
    
    revenue_growth = st.sidebar.slider(
        "Revenue Growth Rate (%)",
        min_value=-10.0,
        max_value=20.0,
        value=5.0,
        step=0.5,
        help="Monthly revenue growth in forecast period"
    ) / 100
    
    staff_growth = st.sidebar.slider(
        "Staff Cost Growth Rate (%)",
        min_value=-5.0,
        max_value=15.0,
        value=3.0,
        step=0.5,
        help="Monthly staff cost growth"
    ) / 100
    
    overhead_growth = st.sidebar.slider(
        "Overhead Growth Rate (%)",
        min_value=-5.0,
        max_value=10.0,
        value=2.0,
        step=0.5,
        help="Monthly overhead growth"
    ) / 100
    
    st.sidebar.markdown("---")
    use_sample_data = st.sidebar.checkbox("Use Sample Data", value=True)
    
    if not use_sample_data:
        st.sidebar.info("📤 Upload your GL export and Budget files")
        gl_file = st.sidebar.file_uploader("Upload GL Data (Excel)", type=['xlsx', 'csv'])
        budget_file = st.sidebar.file_uploader("Upload Budget (Excel)", type=['xlsx', 'csv'])
    
    # Generate/Load Data
    if use_sample_data:
        with st.spinner("Loading sample data..."):
            gl_data = generate_sample_gl_data()
            budget_data = generate_budget_data()
    else:
        if gl_file and budget_file:
            gl_data = pd.read_excel(gl_file) if gl_file.name.endswith('xlsx') else pd.read_csv(gl_file)
            budget_data = pd.read_excel(budget_file) if budget_file.name.endswith('xlsx') else pd.read_csv(budget_file)
        else:
            st.warning("⚠️ Please upload both GL and Budget files, or use sample data")
            return
    
    # Process data
    assumptions = {
        'Revenue': revenue_growth,
        'Staff Costs': staff_growth,
        'Overheads': overhead_growth
    }
    
    actuals = process_actuals(gl_data)
    budget = process_budget(budget_data)
    forecast = create_forecast(actuals, budget, assumptions)
    cashflow = calculate_cashflow(forecast, opening_balance)
    kpis = calculate_kpis(cashflow)
    
    # KPI Cards
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            "Current Cash Balance",
            f"${kpis['current_cash']:,.0f}",
            delta=None,
            help="Cash on hand as of last actual month"
        )
    
    with col2:
        runway_color = "normal" if kpis['cash_runway'] > 6 else "inverse"
        st.metric(
            "Cash Runway",
            f"{kpis['cash_runway']:.1f} months",
            delta=None,
            help=f"Months until cash depletes at avg burn rate (${kpis['avg_burn']:,.0f}/mo)",
            delta_color=runway_color
        )
    
    with col3:
        st.metric(
            "Revenue Growth (YoY)",
            f"{kpis['revenue_growth']:.1f}%",
            delta=None,
            help="Year-over-year revenue growth"
        )
    
    with col4:
        st.metric(
            "Staff Cost Ratio",
            f"{kpis['expense_ratio']:.1f}%",
            delta=None,
            help="Staff costs as % of revenue"
        )
    
    st.markdown("---")
    
    # Tabs
    tab1, tab2, tab3, tab4 = st.tabs(["📊 Dashboard", "📈 Forecast Detail", "📋 Data Tables", "📥 Download"])
    
    with tab1:
        # Cash Balance Trend
        st.subheader("Cash Balance Trend (Actual vs Forecast)")
        
        actuals_df = cashflow[cashflow['Type'] == 'Actual']
        forecast_df = cashflow[cashflow['Type'] == 'Forecast']
        
        fig1 = go.Figure()
        fig1.add_trace(go.Scatter(
            x=actuals_df['Month'],
            y=actuals_df['Closing Balance'],
            mode='lines+markers',
            name='Actual',
            line=dict(color='#4F46E5', width=3),
            marker=dict(size=8)
        ))
        fig1.add_trace(go.Scatter(
            x=forecast_df['Month'],
            y=forecast_df['Closing Balance'],
            mode='lines+markers',
            name='Forecast',
            line=dict(color='#06B6D4', width=3, dash='dash'),
            marker=dict(size=8)
        ))
        fig1.update_layout(
            xaxis_title='Month',
            yaxis_title='Cash Balance ($)',
            hovermode='x unified',
            template='plotly_white',
            height=400
        )
        st.plotly_chart(fig1, use_container_width=True)
        
        # Two columns for next charts
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Monthly Inflows vs Outflows")
            recent_data = cashflow.tail(12)
            
            fig2 = go.Figure()
            fig2.add_trace(go.Bar(
                x=recent_data['Month'],
                y=recent_data['Inflows'],
                name='Inflows',
                marker_color='#10B981'
            ))
            fig2.add_trace(go.Bar(
                x=recent_data['Month'],
                y=recent_data['Outflows'],
                name='Outflows',
                marker_color='#EF4444'
            ))
            fig2.update_layout(
                barmode='group',
                template='plotly_white',
                height=350
            )
            st.plotly_chart(fig2, use_container_width=True)
        
        with col2:
            st.subheader("Expense Breakdown (Latest)")
            latest = actuals_df.iloc[-1]
            
            expenses = {
                'Staff Costs': abs(latest['Staff Costs']),
                'Overheads': abs(latest['Overheads']),
                'Tax': abs(latest['Tax']),
                'CapEx': abs(latest['CapEx'])
            }
            
            fig3 = go.Figure(data=[go.Pie(
                labels=list(expenses.keys()),
                values=list(expenses.values()),
                marker=dict(colors=['#4F46E5', '#06B6D4', '#8B5CF6', '#EC4899'])
            )])
            fig3.update_layout(
                template='plotly_white',
                height=350,
                showlegend=True
            )
            st.plotly_chart(fig3, use_container_width=True)
    
    with tab2:
        st.subheader("Rolling Cashflow Forecast (18 Months)")
        
        display_df = cashflow[[
            'Month', 'Type', 'Opening Balance', 'Inflows', 'Outflows', 
            'Net Cashflow', 'Closing Balance'
        ]].copy()
        
        display_df['Month'] = display_df['Month'].dt.strftime('%b %Y')
        
        # Format numbers
        for col in ['Opening Balance', 'Inflows', 'Outflows', 'Net Cashflow', 'Closing Balance']:
            display_df[col] = display_df[col].apply(lambda x: f"${x:,.0f}")
        
        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
            height=600
        )
    
    with tab3:
        st.subheader("Source Data")
        
        data_tab1, data_tab2 = st.tabs(["GL Actuals", "Budget"])
        
        with data_tab1:
            st.dataframe(gl_data.head(100), use_container_width=True)
            st.caption(f"Showing first 100 of {len(gl_data)} transactions")
        
        with data_tab2:
            st.dataframe(budget_data, use_container_width=True)
    
    with tab4:
        st.subheader("📥 Download Complete Model")
        
        st.markdown("""
        Your Excel file includes:
        - **Dashboard**: Key metrics and KPIs
        - **Cashflow Forecast**: 18-month rolling forecast
        - **GL_Actuals**: Transaction-level data
        - **FY26_Budget**: Monthly budget breakdown
        - **Instructions**: Step-by-step update guide
        """)
        
        excel_file = create_excel_download(cashflow, gl_data, budget_data, kpis)
        
        st.download_button(
            label="⬇️ Download Excel Model",
            data=excel_file,
            file_name=f"Impact_Co_Cashflow_Model_{datetime.now().strftime('%Y%m%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            help="Download the complete cashflow model as Excel"
        )
        
        st.success("✅ Click the button above to download your Excel model")
        
        st.markdown("---")
        st.markdown("""
        ### 🚀 Next Steps
        1. Download the Excel file
        2. Review all tabs and assumptions
        3. Replace sample data with actual GL export
        4. Customize assumptions for your business
        5. Use monthly for forecasting and reporting
        """)

if __name__ == "__main__":
    main()
