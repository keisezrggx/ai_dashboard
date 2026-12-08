import pandas as pd
import streamlit as st
import logging

logging.getLogger('streamlit.runtime.scriptrunner').setLevel(logging.ERROR)

CURRENT_THEME = "light" 
IS_DARK_THEME = False
st.set_page_config(layout="wide")


# -------------------------------------------------
# Cached data loader — avoids re-reading CSVs on every Streamlit re-render
# -------------------------------------------------
@st.cache_data(ttl=3600)
def load_csv(path, **kwargs):
    """Load a CSV once and cache the result for 1 hour."""
    return pd.read_csv(path, **kwargs)


st.sidebar.header("Adjust Data")


# 2 screenshots path
def build_screenshot_path(filename: str):
    filename = str(filename).strip()
    if not filename or filename == '-' or filename.lower() == 'nan':
        return None
    # return f'screenshots/{filename}'
    return f'screenshots/{filename}'

# showing 2 screenshots side by side
def show_image(path: str):
    if not path:
        st.error('Image Restricted.')
        return
    try:
        st.image(path)
    except Exception as e:
        st.info('No image.')
    

st.title("AI Human Agent QC Sampling")

# Load data
df = load_csv("dataset_qc/sampling_agent.csv")
# df = pd.read_csv('dataset_qc/sampling_summary.csv')
df.columns = df.columns.str.strip()
df.fillna('-', inplace=True)
df['tanggal_pengerjaan'] = pd.to_datetime(df['tanggal_pengerjaan'], 
errors='coerce').dt.date
df['tanggal_meeting'] = pd.to_datetime(df['tanggal_meeting'], errors='coerce').dt.date

meeting_data = {}

for _, row in df.iterrows():
    tanggal_meeting = row['tanggal_meeting']
    checker = row['nama_qc']
    agent = row['nama_sampling']

    # Ambil nama file gambar
    screenshot_file_1 = build_screenshot_path(row.get('file_screenshot', ''))
    screenshot_file_2 = build_screenshot_path(row.get('file_screenshot_2', ''))
    screenshot_file_3 = build_screenshot_path(row.get('file_screenshot_3', ''))

    # Siapkan teks recheck
    sections = []

    mapping = [
        # static data
        {
            'type': 'static',
            'col': 'asi/afi',
            'label': 'Comp'
        },

        {
            'type': 'static',
            'col': 'chat_id',
            'label': 'Chat ID'
        },

        {
            'type': 'static',
            'col': 'code_robot',
            'label': 'Code Robot'
        },

        {
            'type': 'static',
            'col': 'description',
            'label': 'Description'
        },

        # dynamic data
        {
            'type': 'compare',
            'final': 'result_qc_ubah', 
            'text_awal': 'result_qc', 
            'label': 'Result QC'
        },
        
        {
            'type': 'compare',
            'final': 'reason_ubah',
            'text_awal': 'reason', 
            'label': 'Reason'
        },
    ]

    asi_afi = str(row.get("asi/afi", "")).strip()
    chat_id = str(row.get("chat_id", "")).strip()
    code_robot = str(row.get("code_robot", "")).strip()
    description = str(row.get("description", "")).strip()

    if asi_afi and chat_id:
        sections.append(
            f"**Comp:** {asi_afi}  \n **Chat ID:** {chat_id}  \n **Code Robot:** {code_robot}  \n"
        )

    for item in mapping:
        if item['type'] == 'compare':

            text_awal = str(row.get(item['text_awal'], '')).strip()
            hasil = str(row.get(item['final'], '')).strip()

            if text_awal:
                sections.append(
                    f'**{item['label']}:** {text_awal}  \n'
                    f'**Diubah:** {hasil}   \n'
                )

    # for item in mapping:
    #     if item['type'] == 'compare':
            
    #         text_awal = str(row.get(item['text_awal'], '')).strip()
    #         hasil = str(row.get(item['final'], '')).strip()

    #         if text_awal:
    #             if item['label'] == 'Revisi Sentimen':
    #                 sections.append(
    #                     f'**Robot Tag:** {sentimen_pengguna}  \n'
    #                     f"**{item['label']}:** {text_awal}  \n"
    #                     f'**Sampling:** {hasil}   \n'
    #                 )
    #             else:
    #                 sections.append(
    #                     f'**Alasan Revisi:** {text_awal}  \n'
    #                     f'**Alasan Sampling:** {hasil}   \n'
    #                 )
    
    if not sections and not (screenshot_file_1 or screenshot_file_2):
        continue

    entry = {
        'checker': checker,
        'agent': agent,
        'text': f'**Checker:** {checker}' + ('\n\n' + '\n'.join(sections) if sections else ''),
        'file_1': screenshot_file_1,
        'file_2': screenshot_file_2,
        'file_3': screenshot_file_3
    }

    if tanggal_meeting not in meeting_data:
        meeting_data[tanggal_meeting] = []

    meeting_data[tanggal_meeting].append(entry)

dates = sorted(meeting_data.keys())

if not dates:
    st.warning('Tidak ada data meeting.')
    st.stop() 

# === Sidebar: Pilih Tanggal ===
selected_date = st.sidebar.date_input(
    'Tanggal Meeting',
    value=max(meeting_data.keys()),
    min_value=min(meeting_data.keys()),
    max_value=max(meeting_data.keys())
)

if selected_date not in meeting_data:
    st.warning(f'Tidak ada data untuk tanggal {selected_date.strftime('%d %B %Y')}')
    st.stop()

# Date filter
manual_order = ['Neneng', 'Aul', 'Reza', 'Azer']
agent_list = [agent for agent in manual_order if agent in {entry['agent'] for entry in meeting_data[selected_date]}]
selected_agent = st.sidebar.radio('Agent Sampling', agent_list)

st.markdown(f"### {selected_agent}")

filtered_entries = [
    item for item in meeting_data[selected_date]
    if item['agent'] == selected_agent
]

for i in range(0, len(filtered_entries), 3):
    row_entries = filtered_entries[i:i+3]
    cols =  st.columns(len(row_entries))

    for idx, item in enumerate(filtered_entries, start=1):

            head_case, head_s = st.columns([0.8, 1.2])
            
            with head_case:
                with st.expander(f'Case {idx}', expanded=False):
                    st.markdown(item['text'], unsafe_allow_html=True)
                    
            with head_s:
                with st.expander(f'Screenshot {idx} - 1', expanded=False):
                    show_image(item.get('file_1'))
                
                with st.expander(f'Screenshot {idx} - 2', expanded=False):
                    show_image(item.get('file_2'))
                
                with st.expander(f'Screenshot {idx} - 3', expanded=False):
                    show_image(item.get('file_3'))


# Page 5
