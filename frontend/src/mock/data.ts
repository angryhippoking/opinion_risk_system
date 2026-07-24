import type { DashboardStats, Opinion, Alert, Report, DataSource, PaginatedData } from '../types'

export const mockDashboardStats: DashboardStats = {
  total_opinions: 28456, today_new: 137, unanalyzed: 42,
  risk_distribution: { high: 128, medium: 896, low: 27432 },
  sentiment_distribution: { positive: 17650, negative: 4268, neutral: 6538 },
  active_alerts: 6, red_alerts: 3,
  sentiment_trend: [
    { date: '07-10', positive: 245, negative: 32, neutral: 89 },
    { date: '07-11', positive: 278, negative: 28, neutral: 102 },
    { date: '07-12', positive: 231, negative: 45, neutral: 77 },
    { date: '07-13', positive: 190, negative: 38, neutral: 95 },
    { date: '07-14', positive: 312, negative: 21, neutral: 118 },
    { date: '07-15', positive: 267, negative: 35, neutral: 84 },
    { date: '07-16', positive: 220, negative: 18, neutral: 67 },
  ],
  sources_status: { total: 38, running: 5, success: 31, error: 2, pending: 0 },
}

const makeOpinion = (id: number, raw_id: number, text: string, summary: string, lang: string, sl: 'positive'|'negative'|'neutral', ss: number, rl: 'high'|'medium'|'low', rt: 'political'|'labor'|'environmental'|'quality'|'other', entities: {name:string,type:string}[], ca: string, aa: string): Opinion => ({
  id, raw_id, text, lang, word_count: text.split(/\s+/).length, summary,
  sentiment_label: sl, sentiment_score: ss, risk_level: rl, risk_type: rt, entities,
  cleaned_at: ca, analyzed_at: aa,
})

export const mockOpinions: PaginatedData<Opinion> = {
  items: [
    makeOpinion(1001,1,'International labor rights organization releases report on Chinese supply chains in Southeast Asia.','国际劳工组织发布中国供应链调查报告。','en','negative',0.82,'high','labor',[{name:'某科技集团',type:'ORG'},{name:'越南',type:'GPE'}],'2026-07-16T08:32:00','2026-07-16T08:35:00'),
    makeOpinion(1002,2,'EU considers new environmental regulations affecting Chinese manufacturers with carbon border tax.','欧盟审议新环保法规，涉及碳关税和产品合规。','en','neutral',0.55,'medium','environmental',[{name:'欧盟',type:'ORG'},{name:'碳关税',type:'TOPIC'}],'2026-07-16T07:15:00','2026-07-16T07:20:00'),
    makeOpinion(1003,3,'中国新能源车企在巴西、墨西哥等拉美国家销量增长，比亚迪巴西市场份额达12%。','中国新能源车企在拉美市场获得积极反响。','zh','positive',0.91,'low','other',[{name:'比亚迪',type:'ORG'},{name:'巴西',type:'GPE'}],'2026-07-16T06:48:00','2026-07-16T06:50:00'),
    makeOpinion(1004,4,'US law firm files class action against Chinese electronics brand for product design defects.','中国电子品牌在北美遭遇集体诉讼。','en','negative',0.88,'high','quality',[{name:'某电子品牌',type:'ORG'},{name:'美国',type:'GPE'}],'2026-07-16T05:20:00','2026-07-16T05:25:00'),
    makeOpinion(1005,5,'中国企业在肯尼亚、埃塞俄比亚的基础设施项目受到当地好评，蒙内铁路累计运送旅客800万人次。','一带一路非洲基建项目获好评。','zh','positive',0.94,'low','political',[{name:'一带一路',type:'TOPIC'},{name:'肯尼亚',type:'GPE'}],'2026-07-16T04:55:00','2026-07-16T05:00:00'),
    makeOpinion(1006,6,"Une ONG publie un rapport sur les conditions de travail dans les usines textiles au Bangladesh.",'NGO报告关注孟加拉纺织工厂劳工条件。','fr','negative',0.75,'medium','labor',[{name:'孟加拉国',type:'GPE'},{name:'纺织业',type:'TOPIC'}],'2026-07-16T03:30:00','2026-07-16T03:35:00'),
    makeOpinion(1007,7,'Washington think tank analyzes Chinese FDI in Latin America reaching $180 billion in 2025.','智库分析中国在拉美投资达1800亿美元。','en','neutral',0.48,'medium','political',[{name:'拉丁美洲',type:'GPE'},{name:'FDI',type:'TOPIC'}],'2026-07-16T02:45:00','2026-07-16T02:50:00'),
    makeOpinion(1008,8,'日本自動車メディアが中国製EVの安全性テスト結果を公表、全体的に良好。','日本汽车媒体公布中国EV安全测试结果。','ja','neutral',0.52,'low','quality',[{name:'日本',type:'GPE'},{name:'EV',type:'TOPIC'}],'2026-07-16T01:30:00','2026-07-16T01:35:00'),
    makeOpinion(1009,9,'한국 인터넷 진흥원, 중국 IT 기업의 개인정보 보호 수준 개선 보고.','韩国机构报告中国IT企业数据保护水平改善。','ko','positive',0.78,'low','other',[{name:'韩国',type:'GPE'},{name:'数据安全',type:'TOPIC'}],'2026-07-15T23:10:00','2026-07-15T23:15:00'),
    makeOpinion(1010,10,'Russische Medien berichten positiv über Technologiepartnerschaft zwischen China und Russland.','俄媒积极报道中俄5G和AI技术合作。','de','positive',0.85,'low','political',[{name:'俄罗斯',type:'GPE'},{name:'5G',type:'TOPIC'}],'2026-07-15T22:00:00','2026-07-15T22:05:00'),
  ],
  total: 48, page: 1, page_size: 20,
}

export const mockAlerts: PaginatedData<Alert> = {
  items: [
    { id:2001,opinion_id:1001,level:'red',rule:'high_negative_risk',title:'红色预警：供应链劳工权益风险',message:'国际劳工组织发布中国供应链调查报告，需立即关注。',status:'active',created_at:'2026-07-16T08:35:00',resolved_at:null },
    { id:2002,opinion_id:1004,level:'red',rule:'high_negative_risk',title:'红色预警：产品质量集体诉讼',message:'中国电子品牌在北美遭遇集体诉讼，涉及产品安全。',status:'active',created_at:'2026-07-16T05:25:00',resolved_at:null },
    { id:2003,opinion_id:1002,level:'orange',rule:'negative_surge',title:'橙色预警：欧盟环保法规舆情上升',message:'欧盟碳关税相关舆情传播量超过阈值。',status:'active',created_at:'2026-07-16T07:20:00',resolved_at:null },
    { id:2004,opinion_id:1006,level:'orange',rule:'negative_surge',title:'橙色预警：纺织工厂条件争议',message:'NGO持续关注供应链劳工条件问题。',status:'active',created_at:'2026-07-16T03:35:00',resolved_at:null },
    { id:2005,opinion_id:1007,level:'yellow',rule:'entity_mentioned',title:'黄色关注：拉美投资地缘风险',message:'智库报告提及地缘政治风险，建议持续关注。',status:'active',created_at:'2026-07-16T02:50:00',resolved_at:null },
    { id:2006,opinion_id:1003,level:'yellow',rule:'entity_mentioned',title:'黄色关注：新能源车企拉美表现',message:'正面舆情但需持续监测竞争态势。',status:'resolved',created_at:'2026-07-15T14:20:00',resolved_at:'2026-07-15T16:00:00' },
    { id:2007,opinion_id:1005,level:'none',rule:'no_alert',title:'无预警',message:'正面舆情，无需预警。',status:'skipped',created_at:'2026-07-15T10:15:00',resolved_at:null },
    { id:2008,opinion_id:1008,level:'none',rule:'no_alert',title:'无预警',message:'中性舆情，无需预警。',status:'skipped',created_at:'2026-07-15T08:00:00',resolved_at:null },
  ],
  total: 8, page: 1, page_size: 20,
}

export const mockReports: PaginatedData<Report> = {
  items: [
    { id:3001,title:'舆情日报 2026-07-16',type:'daily',time_start:'2026-07-16T00:00:00',time_end:'2026-07-16T23:59:59',content_preview:'# 舆情日报...',content_length:2840,generated_at:'2026-07-16T18:00:00' },
    { id:3002,title:'舆情周报 2026-07-10 ~ 2026-07-16',type:'weekly',time_start:'2026-07-10T00:00:00',time_end:'2026-07-16T23:59:59',content_preview:'# 舆情周报...',content_length:5200,generated_at:'2026-07-16T10:00:00' },
    { id:3003,title:'舆情专项报告 2026-07-15',type:'adhoc',time_start:'2026-06-01T00:00:00',time_end:'2026-07-15T23:59:59',content_preview:'# 专项报告...',content_length:6800,generated_at:'2026-07-15T14:00:00' },
  ],
  total: 3, page: 1, page_size: 20,
}

export const mockReportContent: Record<number, string> = {
  3001: '# 舆情日报\n\n## 概述\n测试报告正文。',
  3002: '# 舆情周报\n\n## 概述\n测试周报正文。',
  3003: '# 舆情专项报告\n\n## 概述\n测试专项报告正文。',
}

export const mockSources: PaginatedData<DataSource> = {
  items: [
    { id:1,name:'Reuters',category:'overseas_primary',last_crawl_at:'2026-07-16T08:30:00',last_success_at:'2026-07-16T08:30:00',articles_collected:2340,status:'success',error_log:null },
    { id:2,name:'Xinhua',category:'official_domestic',last_crawl_at:'2026-07-16T08:32:00',last_success_at:'2026-07-16T08:32:00',articles_collected:3450,status:'success',error_log:null },
    { id:3,name:'Reddit',category:'commercial_platforms',last_crawl_at:'2026-07-16T08:31:00',last_success_at:'2026-07-16T08:00:00',articles_collected:4500,status:'running',error_log:null },
    { id:4,name:'Brookings',category:'international_thinktanks',last_crawl_at:'2026-07-16T02:00:00',last_success_at:null,articles_collected:145,status:'running',error_log:'timeout' },
    { id:5,name:'Pew Research',category:'international_thinktanks',last_crawl_at:null,last_success_at:null,articles_collected:0,status:'pending',error_log:null },
  ],
  total: 38, page: 1, page_size: 100,
}
