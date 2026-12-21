"""Downloadable, clearly caveated, server-generated preliminary screening summary."""
from __future__ import annotations
from io import BytesIO
from datetime import date
from html import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether

GREEN=colors.HexColor('#176b59')
DARK=colors.HexColor('#23413d')
PALE=colors.HexColor('#e8f3ed')
GRAY=colors.HexColor('#60756f')
HEAD=colors.HexColor('#f1f5f2')


def clean(value):
    """Escaping also prevents a geocoder-supplied name from becoming PDF markup."""
    return escape(str(value or '').replace('\u2013','-').replace('\u2014','-').replace('\u00b0',' degrees '))


def fmt_score(n):
    return 'Not available' if n is None else f'{round(float(n)*100)}/100'


def build_pdf_report(analysis, baseline, selected_id=None, place_name=None, place_lat=None, place_lon=None):
    out=BytesIO()
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='ReportTitleRC',parent=styles['Title'],fontName='Helvetica-Bold',fontSize=20,leading=24,textColor=GREEN,spaceAfter=8))
    styles.add(ParagraphStyle(name='RCSub',parent=styles['Normal'],fontSize=9,leading=14,textColor=GRAY,spaceAfter=10))
    styles.add(ParagraphStyle(name='RCSection',parent=styles['Heading2'],fontSize=12,leading=16,textColor=GREEN,spaceBefore=13,spaceAfter=7))
    styles.add(ParagraphStyle(name='RCBody',parent=styles['BodyText'],fontSize=9,leading=14,spaceAfter=8))
    styles.add(ParagraphStyle(name='RCCell',parent=styles['Normal'],fontSize=8,leading=11,textColor=DARK))
    styles.add(ParagraphStyle(name='RCCellBold',parent=styles['RCCell'],fontName='Helvetica-Bold'))
    story=[]
    P=lambda s,sty='RCBody':Paragraph(clean(s), styles[sty])
    story += [P('ReChargeSense | Groundwater suitability report','ReportTitleRC'),
              P('Team RenewCrew  |  Hyderabad pilot  |  Generated '+date.today().isoformat(),'RCSub')]
    story.append(P('Preliminary screening only. This report is not a measurement of actual recharge, a prediction of groundwater level, or approval to construct a recharge structure.'))
    current={f['properties']['id']:f['properties'] for f in analysis.get('features',[])}
    original={f['properties']['id']:f['properties'] for f in baseline.get('features',[])}
    if selected_id and selected_id in current:
        p=current[selected_id];b=original.get(selected_id,{})
    else:
        ranked=analysis.get('summary',{}).get('top_candidates',[])
        p=current.get(ranked[0]['id'],{}) if ranked else {}
        b=original.get(p.get('id'),{})
    label=place_name if place_name and selected_id in current else p.get('name','Selected study area')
    story.append(P('Selected area','RCSection'))
    selected_rows=[['Search / selected place',clean(label)],['Scoring cell',clean(p.get('id','Not selected'))],
      ['Baseline suitability',fmt_score(b.get('suitability_score'))],
      ['Scenario suitability',fmt_score(p.get('suitability_score'))],
      ['Scenario classification',clean(p.get('classification','Unavailable'))],
      ['Data factors used',str(len(p.get('available_factors',[])))+' / 5']]
    if place_lat is not None and place_lon is not None and selected_id in current:
        selected_rows.insert(1,['Searched coordinates',f'{float(place_lat):.5f}, {float(place_lon):.5f}'])
    tbl=Table([[P(a,'RCCellBold'),P(c,'RCCell')] for a,c in selected_rows],colWidths=[50*mm,122*mm],hAlign='LEFT')
    tbl.setStyle(TableStyle([('BACKGROUND',(0,0),(0,-1),HEAD),('ROWBACKGROUNDS',(0,0),(-1,-1),[colors.white,colors.HexColor('#fbfcfb')]),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,-1),.3,colors.HexColor('#dee9e3'))]))
    story.append(tbl)
    story.append(P('Scenario assumptions','RCSection'))
    meta=analysis.get('metadata',{})
    story.append(P('Rainfall change: '+str(meta.get('rainfall_change_percent',0))+'%  |  Additional built-up land assumption: '+str(meta.get('urbanization_change_percent',0))+'%'))
    scenario_w=meta.get('weights',{})
    if scenario_w:story.append(P('Factor weights used: '+', '.join(f'{k}: {float(v)*100:.1f}%' for k,v in scenario_w.items())))
    if p:
        story.append(P('How the score is composed','RCSection'))
        factor_names={'rainfall':'Rainfall','soil':'Soil','slope':'Slope','landcover':'Land cover','geology':'Geology'}
        rows=[[P(x,'RCCellBold') for x in ['Factor','Baseline pts','Scenario pts','Change pts']]]
        for k in factor_names:
            old=b.get('contributions',{}).get(k);new=p.get('contributions',{}).get(k)
            rows.append([P(factor_names[k],'RCCell'),P('--' if old is None else f'{old*100:.2f}','RCCell'),
                         P('--' if new is None else f'{new*100:.2f}','RCCell'),
                         P('--' if old is None or new is None else f'{(new-old)*100:+.2f}','RCCell')])
        rows.append([P('TOTAL','RCCellBold'),P(fmt_score(b.get('suitability_score')),'RCCellBold'),P(fmt_score(p.get('suitability_score')),'RCCellBold'),P('--' if b.get('suitability_score') is None or p.get('suitability_score') is None else f'{(p["suitability_score"]-b["suitability_score"])*100:+.2f} pts','RCCellBold')])
        t=Table(rows,colWidths=[48*mm,38*mm,38*mm,48*mm],repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),PALE),('LINEBELOW',(0,0),(-1,-1),.4,colors.HexColor('#d9e6df')),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
        story.append(t)
        if p.get('constraints'):story.append(P('Cell screening restrictions: '+', '.join(p['constraints'])))
    story.append(P('Top eligible scoring areas','RCSection'))
    top=analysis.get('summary',{}).get('top_candidates',[])[:8]
    if top:
        table=[[P(x,'RCCellBold') for x in ['Rank','Area','Score','Class']]]
        for item in top:
            table.append([P(item.get('rank','-'),'RCCell'),P(item.get('name','Unnamed area'),'RCCell'),P(fmt_score(item.get('suitability_score')),'RCCell'),P(item.get('classification','Unknown'),'RCCell')])
        t=Table(table,colWidths=[18*mm,99*mm,25*mm,30*mm],repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),PALE),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,HEAD]),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
        story.append(t)
    story.append(P('Interpretation and limitations','RCSection'))
    story.append(P('Each factor receives a heuristic rating from 0 to 1. Available ratings are combined using normalized weights. Missing factors are excluded rather than invented. A score out of 100 is a relative suitability index, NOT a percent of infiltrated water.'))
    story.append(P('Scenario values are what-if sensitivity tests, not future predictions. Source products include ERA5-Land rainfall, SoilGrids soil, SRTM terrain, ESA WorldCover land cover and available mapped geology. Some well coordinates and readings require verification. Field surveys and expert validation are necessary before engineering decisions.'))
    def footer(canv, doc):
        canv.saveState();w,h=A4
        canv.setStrokeColor(colors.HexColor('#d6e7de'));canv.line(20*mm,18*mm,w-20*mm,18*mm)
        canv.setFillColor(GRAY);canv.setFont('Helvetica',8)
        canv.drawString(20*mm,13*mm,'ReChargeSense - Team RenewCrew | preliminary screening')
        canv.drawRightString(w-20*mm,13*mm,f'Page {doc.page}')
        canv.restoreState()
    doc=SimpleDocTemplate(out,pagesize=A4,rightMargin=20*mm,leftMargin=20*mm,topMargin=18*mm,bottomMargin=23*mm,title='ReChargeSense - Groundwater suitability results',author='Team RenewCrew')
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return out.getvalue()
