function calculateMinutesJs(startStr, endStr) {
    try {
        if (!startStr || !endStr) return 0;

        let parseTime = (str) => {
            let s = str.replace(/\./g, '').toUpperCase().trim();
            if (!s.includes(':')) {
                s = s.includes(' ') ? s.replace(' ', ':00 ') : s + ':00';
            }
            let hasAMPM = s.includes('AM') || s.includes('PM');
            return { s, hasAMPM };
        };

        let start = parseTime(startStr);
        let end = parseTime(endStr);

        if (start.hasAMPM && !end.hasAMPM) {
            end.s += " " + (start.s.includes("PM") ? "PM" : "AM");
        } else if (end.hasAMPM && !start.hasAMPM) {
            start.s += " " + (end.s.includes("PM") ? "PM" : "AM");
        } else if (!start.hasAMPM && !end.hasAMPM) {
            start.s += " AM";
            end.s += " AM";
        }

        let toDate = (s) => {
            s = s.replace("AM", " AM").replace("PM", " PM").replace(/\s+/g, ' ');
            let match = s.match(/(\d+):(\d+)\s*(AM|PM)/);
            if (!match) return null;
            let hrs = parseInt(match[1]);
            let mins = parseInt(match[2]);
            if (match[3] === 'PM' && hrs < 12) hrs += 12;
            if (match[3] === 'AM' && hrs === 12) hrs = 0;
            let d = new Date();
            d.setHours(hrs, mins, 0, 0);
            return d;
        };

        let dStart = toDate(start.s);
        let dEnd = toDate(end.s);
        if (!dStart || !dEnd) return 0;

        let diff = (dEnd - dStart) / 60000;
        if (diff < 0) diff += 24 * 60;
        return parseInt(diff) || 0;

    } catch (e) {
        console.error("Time parsing err:", e);
        return 0;
    }
}

console.log("8:00 AM to 9:00 PM: " + calculateMinutesJs("8:00 AM", "9:00 PM"));
console.log("8:00 AM to 9:00 AM: " + calculateMinutesJs("8:00 AM", "9:00 AM"));
console.log("7:00 AM to 9:00 AM: " + calculateMinutesJs("7:00 AM", "9:00 AM"));
console.log("7:00 AM to 9:00 PM: " + calculateMinutesJs("7:00 AM", "9:00 PM"));
console.log("8:00 to 9:00: " + calculateMinutesJs("8:00", "9:00"));
console.log("08:00 AM to 09:00 AM: " + calculateMinutesJs("08:00 AM", "09:00 AM"));
console.log("8 AM to 9 AM: " + calculateMinutesJs("8 AM", "9 AM"));
