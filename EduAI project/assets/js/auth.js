(function() {
    var protectedPages = new Set([
        "dashboard.html",
        "syllabus.html",
        "chatbot.html",
        "create-question.html",
        "exam.html",
        "progress.html",
        "feedback.html",
        "topic.html"
    ]);

    var currentPath = window.location.pathname || "";
    var currentPage = currentPath.split("/").pop() || "index.html";

    if (!protectedPages.has(currentPage)) {
        return;
    }

    var student = localStorage.getItem("eduAiStudent");
    if (!student) {
        var returnTo = currentPage + window.location.search;
        window.location.replace("login.html?returnTo=" + encodeURIComponent(returnTo));
    }
})();
