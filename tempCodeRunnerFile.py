import streamlit as st
import time

# --- PAGE SETUP ---
st.set_page_config(page_title="EduAI Student Mode", layout="wide")

# Custom CSS for the "Student Mode" look
st.markdown("""
    <style>
    .big-font { font-size:30px !important; color: #4F8BF9; font-weight: bold; }
    .unit-box { background-color: #f0f2f6; padding: 20px; border-radius: 10px; margin-bottom: 10px; }
    .note-box { background-color: #e8f4f8; padding: 20px; border-left: 5px solid #4F8BF9; border-radius: 5px; }
    </style>
    """, unsafe_allow_html=True)

# --- THE "BRAIN" (Data) ---
# 1. SYLLABUS DATA (Topics + Emojis for B.Sc & M.Sc)
syllabus_db = {
    "Machine Learning": {
        "B.Sc": [
            ("🤖", "Introduction to AI", "Definition, History, AI vs ML"),
            ("📉", "Supervised Learning", "Linear Regression, Logistic Regression"),
            ("📊", "Unsupervised Learning", "K-Means Clustering, Association Rules"),
            ("🐍", "Python for ML", "NumPy, Pandas, Matplotlib basics"),
            ("✅", "Model Evaluation", "Accuracy, Precision, Recall")
        ],
        "M.Sc": [
            ("🧠", "Neural Networks", "Perceptron, Backpropagation, Activation Fn"),
            ("🌲", "Ensemble Methods", "Random Forest, Adaboost, XGBoost"),
            ("👁️", "Deep Learning (CNN)", "Convolutional Networks for Image"),
            ("🗣️", "NLP Basics", "RNNs, LSTM, Transformers"),
            ("⚙️", "Optimization", "Gradient Descent Variations")
        ]
    }
}

# 2. CLASSROOM DATA (Notes & Video Links)
classroom_content = {
    "Machine Learning": {
        "Introduction to AI": {
            "text": """
            **1. What is AI?**
            Artificial Intelligence is the simulation of human intelligence processes by machines, especially computer systems.
            
            **2. Types of Learning:**
            * **Supervised:** Learning with labeled data (Teacher present).
            * **Unsupervised:** Learning with unlabeled data (Self-discovery).
            * **Reinforcement:** Learning by trial and error (Reward based).
            """,
            "video": "https://www.youtube.com/watch?v=ad79nYk2keg" # AI Explained
        },
        "Supervised Learning": {
            "text": """
            **1. Linear Regression:**
            A method to predict a target variable by fitting the best linear relationship between the dependent and independent variable.
            
            **Equation:** $y = mx + c$
            """,
            "video": "https://www.youtube.com/watch?v=nk2CQITm_eo" # StatQuest
        }
    }
}

# --- SIDEBAR INPUTS ---
st.sidebar.header("🚀 EduAI Dashboard")
mode = st.sidebar.radio("Select Mode:", ["Syllabus Generator", "Virtual Classroom"])

# ==================================================
# MODE 1: SYLLABUS GENERATOR (Your Favorite Style)
# ==================================================
if mode == "Syllabus Generator":
    st.markdown('<p class="big-font">🎓 EduAI: Smart Syllabus & Study Companion</p>', unsafe_allow_html=True)
    
    # Inputs
    course_topic = st.sidebar.text_input("Subject", "Machine Learning")
    level = st.sidebar.selectbox("Current Level", ["B.Sc", "M.Sc"])
    
    if st.sidebar.button("✨ Generate My Roadmap"):
        with st.spinner("🔍 AI is curating the best resources for you..."):
            time.sleep(1.5)
            
            # Logic: Get the correct topics
            if course_topic in syllabus_db and level in syllabus_db[course_topic]:
                topics = syllabus_db[course_topic][level]
                is_real = True
            else:
                topics = []
                is_real = False
            
            st.success(f"Here is your personalized {level} learning path for **{course_topic}**!")
            st.write("---")
            
            # Loop to create cards
            for i in range(5):
                if is_real and i < len(topics):
                    icon, title, details = topics[i]
                else:
                    icon, title, details = ("📘", f"Unit {i+1}: Advanced Concepts", f"Core theory of {course_topic}")
                
                # Dynamic YouTube Link
                yt_query = f"{title} {course_topic} tutorial".replace(" ", "+")
                yt_link = f"https://www.youtube.com/results?search_query={yt_query}"
                
                with st.expander(f"{icon} Unit {i+1}: {title}", expanded=True):
                    st.write(f"**Focus Area:** {details}")
                    st.markdown(f"👉 **[Click to Watch Tutorial]({yt_link})**")

# ==================================================
# MODE 2: VIRTUAL CLASSROOM (The Teacher Replacement)
# ==================================================
elif mode == "Virtual Classroom":
    st.markdown('<p class="big-font">🏫 AI Virtual Classroom</p>', unsafe_allow_html=True)
    st.info("Select a topic from your syllabus to start the lecture.")
    
    # Classroom Inputs
    c_subject = st.selectbox("Select Course:", ["Machine Learning"])
    
    # Get units for the selected subject
    if c_subject in classroom_content:
        c_units = list(classroom_content[c_subject].keys())
        c_selected_unit = st.selectbox("Select Lecture Topic:", c_units)
        
        st.markdown("---")
        
        # Two columns: Notes vs Video
        col1, col2 = st.columns([1.5, 1])
        
        with col1:
            st.subheader(f"📖 Lecture Notes: {c_selected_unit}")
            notes = classroom_content[c_subject][c_selected_unit]["text"]
            st.markdown(f'<div class="note-box">{notes}</div>', unsafe_allow_html=True)
        
        with col2:
            st.subheader("📺 AI Suggested Video")
            video_url = classroom_content[c_subject][c_selected_unit]["video"]
            st.video(video_url)